from django.core.exceptions import ValidationError
from django.db import transaction

from apps.blood_requests.models import RequestMatch
from apps.blood_requests.services import refresh_request_status
from apps.inventory.choices import Status
from apps.inventory.models import InventoryMovement
from .models import BloodReceipt, BloodReceiptItem
from apps.audit.services import audit
from apps.notifications.services import notify


@transaction.atomic
def record_journey_event(unit_id, bank, user, event, description=""):
    from apps.inventory.models import BloodUnit
    from .models import JourneyEvent
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of the responsible blood bank may update the journey.")
    if event not in ("processing", "storage"):
        raise ValidationError("Choose processing or storage for a journey update.")
    if event == "processing" and unit.status not in (Status.TESTING, Status.AVAILABLE):
        raise ValidationError("Processing can only be recorded for a unit in testing or available stock.")
    if event == "storage" and unit.status != Status.AVAILABLE:
        raise ValidationError("Storage can only be recorded for an available unit.")
    row = JourneyEvent.objects.create(unit=unit, event=event, description=description[:255], recorded_by=user, is_demo=unit.is_demo)
    audit("unit.journey_event", user, row, details={"unit_id": unit.pk, "event": event})
    return row


@transaction.atomic
def confirm_receipt(dispatch_id, hospital, user, outcomes, notes=""):
    from .models import BloodDispatch
    dispatch = BloodDispatch.objects.select_for_update().get(pk=dispatch_id, hospital=hospital)
    if any(flag != hospital.is_demo for flag in (dispatch.is_demo, dispatch.bank.is_demo, user.is_demo)):
        raise ValidationError("Simulation and operational dispatches cannot be mixed.")
    if user.role != "hospital" or user.hospital.pk != hospital.pk or not user.is_verified:
        raise ValidationError("Only verified staff at this hospital may confirm receipt.")
    if hasattr(dispatch, "receipt"):
        raise ValidationError("Receipt has already been confirmed.")
    expected = set(dispatch.items.values_list("unit_id", flat=True))
    outcomes = {int(unit_id): outcome for unit_id, outcome in outcomes.items()}
    if set(outcomes) != expected or not expected:
        raise ValidationError("Submit an outcome for every dispatched unit in this shipment.")
    receipt = BloodReceipt.objects.create(dispatch=dispatch, received_by=user, notes=notes, is_demo=dispatch.is_demo)
    for unit_id, outcome in outcomes.items():
        if outcome not in BloodReceiptItem.Outcome.values:
            raise ValidationError("Choose received, damaged, or rejected for each unit.")
        match = RequestMatch.objects.select_for_update().select_related("unit").get(unit_id=unit_id, request=dispatch.request, status=RequestMatch.Status.DISPATCHED)
        unit = match.unit.__class__.objects.select_for_update().get(pk=unit_id)
        to_status = {"received": Status.RECEIVED, "damaged": Status.DAMAGED, "rejected": Status.REJECTED}[outcome]
        BloodReceiptItem.objects.create(receipt=receipt, unit=unit, outcome=outcome, is_demo=dispatch.is_demo)
        InventoryMovement.objects.create(unit=unit, from_status=unit.status, to_status=to_status,
            performed_by=user, note=f"Hospital receipt: {outcome}", is_demo=dispatch.is_demo)
        unit.status = to_status
        unit.save(update_fields=["status", "updated_at"])
        match.status = outcome
        match.save(update_fields=["status", "updated_at"])
    refresh_request_status(dispatch.request)
    audit("dispatch.receipt_confirmed", user, receipt, details={"dispatch_id": dispatch.pk, "outcomes": outcomes})
    notify(dispatch.bank.user, "Hospital receipt confirmed", f"Receipt was recorded for dispatch {dispatch.pk}.", "/dashboard/bank/dispatch/")
    return receipt
