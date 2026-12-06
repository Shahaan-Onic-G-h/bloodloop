from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import audit
from apps.inventory.choices import Component, Status
from apps.inventory.models import BloodUnit
from apps.inventory.services import transition
from .models import ColdChainAlert, ColdChainLimit, QuarantineEvent, TemperatureReading


def _bank_staff(bank, user):
    return user.role == "blood_bank" and user.is_verified and user.bank.pk == bank.pk


@transaction.atomic
def save_limits(bank, user, component, minimum, maximum):
    if not _bank_staff(bank, user):
        raise ValidationError("Verified staff of this bank must configure cold-chain limits.")
    if component not in Component.values:
        raise ValidationError("Choose a valid blood component.")
    try:
        low, high = Decimal(str(minimum)), Decimal(str(maximum))
    except (InvalidOperation, ValueError):
        raise ValidationError("Enter valid temperatures in degrees Celsius.")
    if high <= low or low < -100 or high > 100:
        raise ValidationError("Temperature limits must be ordered and within -100°C to 100°C.")
    limit, _ = ColdChainLimit.objects.update_or_create(bank=bank, component=component,
        defaults={"minimum_celsius": low, "maximum_celsius": high, "updated_by": user})
    audit("cold_chain.limit_updated", user, limit, details={"component": component, "min": str(low), "max": str(high)})
    return limit


@transaction.atomic
def record_simulated_reading(bank, user, component, temperature, is_demo=False):
    if not _bank_staff(bank, user):
        raise ValidationError("Verified staff of this bank must record cold-chain readings.")
    if component not in Component.values:
        raise ValidationError("Choose a valid blood component.")
    try:
        value = Decimal(str(temperature))
    except (InvalidOperation, ValueError):
        raise ValidationError("Enter a valid temperature in degrees Celsius.")
    if not Decimal("-100") <= value <= Decimal("100"):
        raise ValidationError("Temperature must be within -100°C to 100°C.")
    reading = TemperatureReading.objects.create(bank=bank, component=component,
        temperature_celsius=value, recorded_by=user, is_simulated=True, is_demo=is_demo)
    limit = ColdChainLimit.objects.filter(bank=bank, component=component).first()
    alert = None
    if limit and not limit.minimum_celsius <= value <= limit.maximum_celsius:
        alert = ColdChainAlert.objects.create(reading=reading, minimum_celsius=limit.minimum_celsius,
            maximum_celsius=limit.maximum_celsius)
        audit("cold_chain.alert_created", user, alert, details={"reading_id": reading.pk, "simulated": True, "demo": is_demo})
    audit("cold_chain.reading_recorded", user, reading, details={"simulated": True, "alert": bool(alert), "demo": is_demo})
    return reading, alert


@transaction.atomic
def quarantine_unit(alert_id, unit_id, bank, user, reason):
    alert = ColdChainAlert.objects.select_for_update().select_related("reading").get(pk=alert_id, reading__bank=bank)
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank)
    if not _bank_staff(bank, user):
        raise ValidationError("Verified staff of this bank must quarantine inventory.")
    if alert.status != ColdChainAlert.Status.OPEN or unit.status != Status.AVAILABLE:
        raise ValidationError("Only available inventory can be quarantined under an open alert.")
    if unit.component != alert.reading.component:
        raise ValidationError("Unit component must match the temperature alert.")
    reason = reason.strip()
    if not reason:
        raise ValidationError("Record a quarantine reason.")
    transition(unit.pk, bank, Status.QUARANTINED, user, f"Cold-chain alert {alert.pk}: {reason}")
    event = QuarantineEvent.objects.create(unit=unit, alert=alert, reason=reason[:255], created_by=user)
    audit("cold_chain.unit_quarantined", user, event)
    return event


@transaction.atomic
def review_quarantine(event_id, bank, user, decision, reason=""):
    event = QuarantineEvent.objects.select_for_update().select_related("unit", "alert").get(pk=event_id, unit__bank=bank)
    if not _bank_staff(bank, user):
        raise ValidationError("Verified staff of this bank must review quarantined units.")
    if event.status != QuarantineEvent.Status.QUARANTINED:
        raise ValidationError("This quarantine has already been resolved.")
    if decision not in ("release", "discard") or not reason.strip():
        raise ValidationError("Choose release or discard and enter a review reason.")
    if decision == "release":
        transition(event.unit_id, bank, Status.AVAILABLE, user, f"Quarantine release after review: {reason.strip()}")
        event.status = QuarantineEvent.Status.RELEASED
    else:
        transition(event.unit_id, bank, Status.DISCARDED, user, f"Quarantine discard: {reason.strip()}")
        event.status = QuarantineEvent.Status.DISCARDED
    event.reviewed_by = user
    event.reviewed_at = timezone.now()
    event.reason = f"{event.reason}; review: {reason.strip()}"[:255]
    event.save(update_fields=["status", "reviewed_by", "reviewed_at", "reason"])
    audit(f"cold_chain.quarantine_{decision}", user, event)
    return event
