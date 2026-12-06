from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import Component
from apps.inventory.models import BloodUnit
from .models import ColdChainAlert, ColdChainLimit, QuarantineEvent, TemperatureReading
from .services import quarantine_unit, record_simulated_reading, review_quarantine, save_limits


def _bank(request):
    if not request.user.is_verified:
        raise PermissionDenied("Verified bank staff required.")
    return get_object_or_404(BloodBank, user=request.user)


@role_required("blood_bank")
def dashboard(request):
    bank = _bank(request)
    limits = list(ColdChainLimit.objects.filter(bank=bank).order_by("component"))
    readings = TemperatureReading.objects.filter(bank=bank).select_related("recorded_by").order_by("-observed_at")[:50]
    alerts = ColdChainAlert.objects.filter(reading__bank=bank, status=ColdChainAlert.Status.OPEN).select_related("reading")
    quarantines = QuarantineEvent.objects.filter(unit__bank=bank, status=QuarantineEvent.Status.QUARANTINED).select_related("unit", "alert")
    return render(request, "cold_chain/dashboard.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"],
        "limits": limits, "readings": readings, "alerts": alerts, "quarantines": quarantines,
        "components": Component, "available_units": BloodUnit.objects.filter(bank=bank, status="available")})


@role_required("blood_bank")
@require_POST
def configure_limit(request):
    bank = _bank(request)
    try:
        save_limits(bank, request.user, request.POST.get("component", ""),
            request.POST.get("minimum_celsius", ""), request.POST.get("maximum_celsius", ""))
        messages.success(request, "Cold-chain alert limits saved. Use limits from your local approved procedure.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("cold_chain:dashboard")


@role_required("blood_bank")
@require_POST
def simulated_reading(request):
    bank = _bank(request)
    try:
        _, alert = record_simulated_reading(bank, request.user, request.POST.get("component", ""),
            request.POST.get("temperature_celsius", ""))
        messages.warning(request, "Simulated out-of-range reading created an alert." if alert else "Simulated reading recorded; no configured limit was exceeded.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("cold_chain:dashboard")


@role_required("blood_bank")
@require_POST
def quarantine(request, alert_id):
    bank = _bank(request)
    try:
        quarantine_unit(alert_id, request.POST.get("unit_id", ""), bank, request.user, request.POST.get("reason", ""))
        messages.success(request, "Inventory quarantined and recorded in its audit journey.")
    except (ValidationError, ColdChainAlert.DoesNotExist, BloodUnit.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Alert or unit not found.")
    return redirect("cold_chain:dashboard")


@role_required("blood_bank")
@require_POST
def resolve_quarantine(request, event_id):
    bank = _bank(request)
    try:
        review_quarantine(event_id, bank, request.user, request.POST.get("decision", ""), request.POST.get("reason", ""))
        messages.success(request, "Quarantine review recorded.")
    except (ValidationError, QuarantineEvent.DoesNotExist, BloodUnit.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Quarantine record not found.")
    return redirect("cold_chain:dashboard")


@role_required("blood_bank")
@require_POST
def review_alert(request, alert_id):
    bank = _bank(request)
    alert = get_object_or_404(ColdChainAlert, pk=alert_id, reading__bank=bank, status=ColdChainAlert.Status.OPEN)
    note = request.POST.get("review_note", "").strip()
    if not note:
        messages.error(request, "Enter how the out-of-range reading was reviewed.")
    else:
        alert.status = ColdChainAlert.Status.REVIEWED
        alert.reviewed_by = request.user
        alert.reviewed_at = timezone.now()
        alert.review_note = note[:255]
        alert.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note"])
        messages.success(request, "Alert review recorded. Any affected stock must be handled separately.")
    return redirect("cold_chain:dashboard")
