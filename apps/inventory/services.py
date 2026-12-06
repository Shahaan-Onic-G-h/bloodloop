from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from .choices import Status
from .models import BloodDisposal, BloodTest, BloodUnit, InventoryMovement
from apps.audit.services import audit

S = Status
ALLOWED = {
    S.COLLECTED: [S.TESTING, S.DISCARDED],
    S.TESTING: [S.AVAILABLE, S.DISCARDED],   # release to stock only after qualified staff confirm testing
    S.QUARANTINED: [S.AVAILABLE, S.DISCARDED],
    S.AVAILABLE: [S.RESERVED, S.DISCARDED, S.QUARANTINED],
    S.RESERVED: [S.AVAILABLE, S.DISPATCHED, S.DISCARDED],
    S.DISPATCHED: [], S.DISCARDED: [],
}
REQUIRED_TESTS = ("ABO_RH", "TTI")


def next_statuses(unit):
    return [(s.value, s.label) for s in ALLOWED[unit.status]]


@transaction.atomic
def register_unit(bank, user, **fields):
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may register donations.")
    if not fields.get("expiry_date") or not fields.get("collected_on") or fields["expiry_date"] <= fields["collected_on"]:
        raise ValidationError("Expiry must be after the collection date.")
    if fields["collected_on"] > date.today():
        raise ValidationError("Collection date cannot be in the future.")
    if not 1 <= fields.get("volume_ml", 350) <= 1000:
        raise ValidationError("Volume must be between 1 and 1,000 ml.")
    location = str(fields.get("storage_location", "")).strip()
    if not location:
        raise ValidationError("Enter the unit's storage location.")
    fields["storage_location"] = location[:100]
    unit = BloodUnit.objects.create(bank=bank, **fields)
    InventoryMovement.objects.create(unit=unit, to_status=unit.status, performed_by=user, note="Collection registered", is_demo=unit.is_demo)
    audit("unit.registered", user, unit)
    return unit


@transaction.atomic
def correct_unit(unit_id, bank, user, **fields):
    """Allow audited metadata corrections before safety tests or release."""
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may edit unit records.")
    if unit.status not in (S.COLLECTED, S.TESTING) or unit.tests.exists():
        raise ValidationError("Unit details are locked after testing begins; record a correction through an administrator.")
    reason = str(fields.pop("correction_reason", "")).strip()
    if not reason:
        raise ValidationError("Enter a reason for this correction.")
    if not fields.get("expiry_date") or not fields.get("collected_on") or fields["expiry_date"] <= fields["collected_on"]:
        raise ValidationError("Expiry must be after the collection date.")
    if not 1 <= fields.get("volume_ml", 0) <= 1000:
        raise ValidationError("Volume must be between 1 and 1,000 ml.")
    location = str(fields.get("storage_location", "")).strip()
    if not location:
        raise ValidationError("Enter the unit's storage location.")
    fields["storage_location"] = location[:100]
    previous = {key: getattr(unit, key) for key in fields}
    for key, value in fields.items():
        setattr(unit, key, value)
    unit.save(update_fields=[*fields.keys(), "updated_at"])
    InventoryMovement.objects.create(unit=unit, from_status=unit.status, to_status=unit.status,
        performed_by=user, note=f"Record corrected: {reason}"[:255], is_demo=unit.is_demo)
    audit("unit.corrected", user, unit, details={"before": {k: str(v) for k, v in previous.items()},
        "after": {k: str(getattr(unit, k)) for k in fields}, "reason": reason[:255]})
    return unit


@transaction.atomic
def transition(unit_id, bank, to_status, user, note=""):
    """Row-locked status change so two staff can't act on the same unit at once."""
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may change unit status.")
    if to_status not in [s.value for s in ALLOWED[unit.status]]:
        raise ValidationError(f"A {unit.get_status_display().lower()} unit cannot move to '{to_status}'.")
    if to_status in (S.AVAILABLE, S.RESERVED) and unit.expiry_date < date.today():
        raise ValidationError("This unit has passed its expiry date. Discard it instead.")
    if to_status == S.AVAILABLE:
        passed = set(unit.tests.filter(result=BloodTest.Result.PASSED, tested_by__role="blood_bank").values_list("test_type", flat=True))
        missing = set(REQUIRED_TESTS) - passed
        if missing:
            raise ValidationError("Record passed ABO/Rh and transfusion-transmissible infection tests before release.")
    if to_status == S.RESERVED:
        raise ValidationError("Units can only be reserved through an approved blood request.")
    if to_status == S.DISCARDED and not note.strip():
        raise ValidationError("Enter a reason before discarding a unit.")
    InventoryMovement.objects.create(unit=unit, from_status=unit.status, to_status=to_status, performed_by=user, note=note, is_demo=unit.is_demo)
    unit.status = to_status
    unit.save(update_fields=["status", "updated_at"])
    if to_status == S.DISCARDED:
        BloodDisposal.objects.create(unit=unit, reason=note.strip(), disposed_by=user, is_demo=unit.is_demo)
    audit(f"unit.{to_status}", user, unit, details={"from_status": str(unit.movements.order_by("-created_at").first().from_status), "note": note[:255]})
    return unit


@transaction.atomic
def record_test(unit_id, bank, user, test_type, result, notes=""):
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk:
        raise ValidationError("Only staff of the responsible blood bank may record test results.")
    if unit.status != S.TESTING:
        raise ValidationError("Testing records can only be added while a unit is in testing.")
    if test_type not in REQUIRED_TESTS:
        raise ValidationError("Select one of the required blood safety tests.")
    if result not in BloodTest.Result.values:
        raise ValidationError("Select a valid test result.")
    record = BloodTest.objects.create(unit=unit, test_type=test_type, result=result, tested_by=user, notes=notes, is_demo=unit.is_demo)
    InventoryMovement.objects.create(unit=unit, from_status=unit.status, to_status=unit.status, performed_by=user,
                                     note=f"{test_type}: {result}", is_demo=unit.is_demo)
    audit("unit.test_recorded", user, record, details={"unit_id": unit.pk, "test_type": test_type, "result": result})
    return record
