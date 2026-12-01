from django.core.exceptions import ValidationError
from django.db import transaction

from apps.inventory.choices import Status
from apps.inventory.models import InventoryMovement
from .models import BloodRequest, RequestMatch
from apps.audit.services import audit
from apps.notifications.services import notify


@transaction.atomic
def create_blood_request(hospital, user, **fields):
    if user.role != "hospital" or not user.is_verified or user.hospital.pk != hospital.pk:
        raise ValidationError("Only verified staff may create requests for their hospital.")
    request = BloodRequest.objects.create(hospital=hospital, **fields)
    audit("request.created", user, request)
    return request


@transaction.atomic
def reserve_unit(request_id, unit_id, bank, user):
    from apps.inventory.models import BloodUnit
    request = BloodRequest.objects.select_for_update().get(pk=request_id, status__in=[BloodRequest.Status.OPEN, BloodRequest.Status.PARTIAL])
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may reserve units.")
    if unit.status != Status.AVAILABLE or unit.expiry_date < date.today():
        raise ValidationError("Only available, unexpired units can be reserved.")
    if unit.blood_group != request.blood_group or unit.component != request.component:
        raise ValidationError("Choose stock with the same requested group and component. Clinical suitability requires staff review.")
    active_matches = request.matches.exclude(status__in=[RequestMatch.Status.DECLINED, RequestMatch.Status.REJECTED, RequestMatch.Status.DAMAGED]).count()
    if active_matches >= request.units_requested:
        raise ValidationError("This request already has enough unit matches.")
    unit.status = Status.RESERVED
    unit.save(update_fields=["status", "updated_at"])
    InventoryMovement.objects.create(unit=unit, from_status=Status.AVAILABLE, to_status=Status.RESERVED,
                                     performed_by=user, note=f"Reserved for request {request.pk}", is_demo=unit.is_demo or request.is_demo)
    match = RequestMatch.objects.create(request=request, unit=unit, bank=bank, status=RequestMatch.Status.RESERVED,
                                        is_demo=request.is_demo or unit.is_demo)
    audit("request.unit_reserved", user, match, details={"request_id": request.pk, "unit_id": unit.pk})
    return match


@transaction.atomic
def approve_match(match_id, bank, user):
    match = RequestMatch.objects.select_for_update().select_related("request").get(pk=match_id, bank=bank)
    unit = match.unit.__class__.objects.select_for_update().get(pk=match.unit_id, bank=bank)
    if match.status != RequestMatch.Status.RESERVED or unit.status != Status.RESERVED:
        raise ValidationError("This reservation is no longer awaiting approval.")
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may approve a reservation.")
    match.status = RequestMatch.Status.APPROVED
    match.save(update_fields=["status", "updated_at"])
    active = match.request.matches.exclude(status__in=[RequestMatch.Status.DECLINED, RequestMatch.Status.REJECTED, RequestMatch.Status.DAMAGED]).count()
    match.request.status = BloodRequest.Status.APPROVED if active >= match.request.units_requested else BloodRequest.Status.PARTIAL
    match.request.save(update_fields=["status", "updated_at"])
    audit("request.match_approved", user, match)
    notify(match.request.hospital.user, "Blood request match approved", f"A bank approved a match for request {match.request_id}.")
    return match


@transaction.atomic
def decline_match(match_id, bank, user):
    match = RequestMatch.objects.select_for_update().select_related("request").get(pk=match_id, bank=bank, status=RequestMatch.Status.RESERVED)
    unit = match.unit.__class__.objects.select_for_update().get(pk=match.unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may decline a match.")
    unit.status = Status.AVAILABLE
    unit.save(update_fields=["status", "updated_at"])
    InventoryMovement.objects.create(unit=unit, from_status=Status.RESERVED, to_status=Status.AVAILABLE,
                                     performed_by=user, note=f"Reservation declined for request {match.request_id}", is_demo=unit.is_demo or match.request.is_demo)
    match.status = RequestMatch.Status.DECLINED
    match.save(update_fields=["status", "updated_at"])
    audit("request.match_declined", user, match)
    notify(match.request.hospital.user, "Blood request match declined", f"A bank declined a match for request {match.request_id}.")
    refresh_request_status(match.request)
    return match


@transaction.atomic
def dispatch_match(match_id, bank, user, vehicle="", courier="", tracking_reference="", estimated_arrival=None):
    from apps.tracking.models import BloodDispatch, BloodDispatchItem
    match = RequestMatch.objects.select_for_update().select_related("request", "request__hospital").get(pk=match_id, bank=bank)
    unit = match.unit.__class__.objects.select_for_update().get(pk=match.unit_id, bank=bank)
    if match.status != RequestMatch.Status.APPROVED or unit.status != Status.RESERVED:
        raise ValidationError("Only an approved, reserved unit can be dispatched.")
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may dispatch units.")
    dispatch = BloodDispatch.objects.create(request=match.request, bank=bank, hospital=match.request.hospital,
        vehicle=vehicle, courier=courier, tracking_reference=tracking_reference,
        estimated_arrival=estimated_arrival, dispatched_by=user, is_demo=unit.is_demo or match.request.is_demo)
    BloodDispatchItem.objects.create(dispatch=dispatch, unit=unit, is_demo=dispatch.is_demo)
    unit.status = Status.DISPATCHED
    unit.save(update_fields=["status", "updated_at"])
    InventoryMovement.objects.create(unit=unit, from_status=Status.RESERVED, to_status=Status.DISPATCHED,
                                     performed_by=user, note=f"Dispatch {dispatch.pk}", is_demo=dispatch.is_demo)
    match.status = RequestMatch.Status.DISPATCHED
    match.save(update_fields=["status", "updated_at"])
    audit("dispatch.created", user, dispatch, details={"unit_id": unit.pk})
    notify(match.request.hospital.user, "Blood unit dispatched", f"A unit for request {match.request_id} has been dispatched.", "/dashboard/hospital/dispatch/")
    refresh_request_status(match.request)
    return dispatch


def refresh_request_status(request):
    request = BloodRequest.objects.select_for_update().get(pk=request.pk)
    matches = request.matches.all()
    received = matches.filter(status=RequestMatch.Status.RECEIVED).count()
    active = matches.exclude(status__in=[RequestMatch.Status.DECLINED, RequestMatch.Status.REJECTED, RequestMatch.Status.DAMAGED]).count()
    if received >= request.units_requested:
        status = BloodRequest.Status.FULFILLED
    elif received or active >= request.units_requested:
        status = BloodRequest.Status.PARTIAL if received else BloodRequest.Status.APPROVED
    else:
        status = BloodRequest.Status.OPEN
    if request.status != status:
        request.status = status
        request.save(update_fields=["status", "updated_at"])
from datetime import date

