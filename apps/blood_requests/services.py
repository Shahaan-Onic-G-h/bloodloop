from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.inventory.choices import BloodGroup, Component, Status
from apps.compatibility.rules import compatible
from apps.inventory.models import InventoryMovement
from .models import BloodRequest, RequestMatch
from apps.audit.services import audit
from apps.notifications.services import notify


@transaction.atomic
def create_blood_request(hospital, user, **fields):
    if user.role != "hospital" or not user.is_verified or user.hospital.pk != hospital.pk:
        raise ValidationError("Only verified staff may create requests for their hospital.")
    if hospital.is_demo != user.is_demo:
        raise ValidationError("Simulation and operational hospital records cannot be mixed.")
    fields.setdefault("is_demo", user.is_demo)
    _validate_request_fields(fields)
    request = BloodRequest.objects.create(hospital=hospital, **fields)
    audit("request.created", user, request)
    return request


def _validate_request_fields(fields):
    if fields.get("blood_group") not in BloodGroup.values or fields.get("component") not in Component.values:
        raise ValidationError("Choose a valid blood group and component.")
    try:
        units_requested = int(fields.get("units_requested", 0))
    except (TypeError, ValueError):
        units_requested = 0
    if not 1 <= units_requested <= 100:
        raise ValidationError("Request between 1 and 100 units.")
    historic_demo = bool(fields.get("is_demo") and fields.get("created_at") and fields["created_at"] <= timezone.now())
    if fields.get("needed_by") is None or (fields["needed_by"] <= timezone.now() and not historic_demo):
        raise ValidationError("Needed-by time must be in the future.")
    if fields.get("urgency", "routine") not in ("routine", "urgent", "emergency"):
        raise ValidationError("Choose a valid urgency.")
    if len(fields.get("notes", "")) > 500:
        raise ValidationError("Notes must be 500 characters or fewer.")
    if len(fields.get("patient_reference", "")) > 32:
        raise ValidationError("Patient case references must be 32 characters or fewer.")


@transaction.atomic
def update_blood_request(request_id, hospital, user, **fields):
    obj = BloodRequest.objects.select_for_update().get(pk=request_id, hospital=hospital)
    if user.role != "hospital" or not user.is_verified or user.hospital.pk != hospital.pk:
        raise ValidationError("Only verified staff may edit requests for their hospital.")
    if obj.status != BloodRequest.Status.OPEN or obj.matches.exists():
        raise ValidationError("A request can only be edited while open and unmatched.")
    _validate_request_fields(fields)
    for key, value in fields.items():
        setattr(obj, key, value)
    obj.save(update_fields=[*fields.keys(), "updated_at"])
    audit("request.updated", user, obj)
    return obj


@transaction.atomic
def cancel_blood_request(request_id, hospital, user):
    obj = BloodRequest.objects.select_for_update().get(pk=request_id, hospital=hospital)
    if user.role != "hospital" or not user.is_verified or user.hospital.pk != hospital.pk:
        raise ValidationError("Only verified staff may cancel requests for their hospital.")
    if obj.status not in (BloodRequest.Status.OPEN, BloodRequest.Status.PARTIAL, BloodRequest.Status.APPROVED):
        raise ValidationError("This request can no longer be cancelled.")
    matches = list(obj.matches.select_for_update().select_related("unit").order_by("unit_id"))
    if any(m.status in (RequestMatch.Status.DISPATCHED, RequestMatch.Status.RECEIVED) for m in matches):
        raise ValidationError("A request with dispatched or received units cannot be cancelled.")
    for match in matches:
        if match.status in (RequestMatch.Status.RESERVED, RequestMatch.Status.APPROVED):
            unit = match.unit.__class__.objects.select_for_update().get(pk=match.unit_id)
            if unit.status == Status.RESERVED:
                unit.status = Status.AVAILABLE
                unit.save(update_fields=["status", "updated_at"])
                InventoryMovement.objects.create(unit=unit, from_status=Status.RESERVED, to_status=Status.AVAILABLE,
                    performed_by=user, note=f"Request {obj.pk} cancelled", is_demo=unit.is_demo or obj.is_demo)
            match.status = RequestMatch.Status.CANCELLED
            match.save(update_fields=["status", "updated_at"])
    obj.status = BloodRequest.Status.CANCELLED
    obj.save(update_fields=["status", "updated_at"])
    audit("request.cancelled", user, obj)
    return obj


@transaction.atomic
def reserve_unit(request_id, unit_id, bank, user):
    from apps.inventory.models import BloodUnit
    request = BloodRequest.objects.select_for_update().get(pk=request_id, status__in=[BloodRequest.Status.OPEN, BloodRequest.Status.PARTIAL])
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if any(flag != bank.is_demo for flag in (request.is_demo, request.hospital.is_demo, unit.is_demo, user.is_demo)):
        raise ValidationError("Simulation and operational records cannot be matched together.")
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may reserve units.")
    if unit.status != Status.AVAILABLE or unit.expiry_date < date.today():
        raise ValidationError("Only available, unexpired units can be reserved.")
    if unit.request_match.exclude(status__in=[RequestMatch.Status.DECLINED, RequestMatch.Status.REJECTED,
            RequestMatch.Status.DAMAGED, RequestMatch.Status.CANCELLED]).exists():
        raise ValidationError("This unit already has an active request match.")
    exact_match = unit.blood_group == request.blood_group and unit.component == request.component
    emergency_rbc_match = (request.urgency == "emergency" and request.component == Component.RBC
        and unit.component == Component.RBC and compatible(unit.blood_group, request.blood_group, Component.RBC))
    if not exact_match and not emergency_rbc_match:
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
    if any(flag != bank.is_demo for flag in (match.is_demo, match.request.is_demo, match.request.hospital.is_demo, unit.is_demo, user.is_demo)):
        raise ValidationError("Simulation and operational records cannot be matched together.")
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
    if any(flag != bank.is_demo for flag in (match.is_demo, match.request.is_demo, match.request.hospital.is_demo, unit.is_demo, user.is_demo)):
        raise ValidationError("Simulation and operational records cannot be dispatched together.")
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
    if request.status == BloodRequest.Status.CANCELLED:
        return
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

