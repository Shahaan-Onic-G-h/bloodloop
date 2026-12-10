from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital
from apps.inventory.models import BloodUnit
from apps.blood_requests.models import RequestMatch
from .models import BloodDispatch
from .services import confirm_receipt, record_journey_event
from apps.blood_requests.services import dispatch_match


def _context(role, **kwargs):
    return {"role": role, "sidebar": SIDEBAR[role], **kwargs}


@role_required("blood_bank")
def bank_dispatches(request):
    bank = get_object_or_404(BloodBank, user=request.user)
    pending = RequestMatch.objects.filter(bank=bank, is_demo=bank.is_demo, status=RequestMatch.Status.RESERVED).select_related("request", "unit", "request__hospital")
    approved = RequestMatch.objects.filter(bank=bank, is_demo=bank.is_demo, status=RequestMatch.Status.APPROVED).select_related("request", "request__hospital", "unit")
    dispatches = BloodDispatch.objects.filter(bank=bank, is_demo=bank.is_demo).prefetch_related("items__unit", "receipt__items").order_by("-dispatched_at")
    return render(request, "tracking/bank.html", _context("blood_bank", pending=pending, approved=approved, dispatches=dispatches))


@role_required("blood_bank")
@require_POST
def create_dispatch(request, match_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        dispatch_match(match_id, bank, request.user, vehicle=request.POST.get("vehicle", "")[:100], courier=request.POST.get("courier", "")[:120],
            tracking_reference=request.POST.get("tracking_reference", "")[:100])
        messages.success(request, "Dispatch recorded. The hospital can now confirm receipt per unit.")
    except (ValidationError, RequestMatch.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "This match is no longer available.")
    return redirect("tracking:bank")


@role_required("hospital")
def hospital_dispatches(request):
    hospital = get_object_or_404(Hospital, user=request.user)
    dispatches = BloodDispatch.objects.filter(hospital=hospital, is_demo=hospital.is_demo).prefetch_related("items__unit", "receipt__items").order_by("-dispatched_at")
    return render(request, "tracking/hospital.html", _context("hospital", dispatches=dispatches))


@role_required("hospital")
@require_POST
def receive_dispatch(request, dispatch_id):
    hospital = get_object_or_404(Hospital, user=request.user)
    dispatch = get_object_or_404(BloodDispatch.objects.prefetch_related("items"), pk=dispatch_id, hospital=hospital)
    outcomes = {str(item.unit_id): request.POST.get(f"outcome_{item.unit_id}", "") for item in dispatch.items.all()}
    try:
        confirm_receipt(dispatch_id, hospital, request.user, outcomes, request.POST.get("notes", "")[:500])
        messages.success(request, "Receipt saved. Each unit's journey has been updated.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("tracking:hospital")


@role_required("blood_bank", "hospital")
def journey(request, unit_id):
    if request.user.role == "blood_bank":
        bank = get_object_or_404(BloodBank, user=request.user)
        unit = get_object_or_404(BloodUnit, pk=unit_id, bank=bank)
    else:
        hospital = get_object_or_404(Hospital, user=request.user)
        unit = get_object_or_404(BloodUnit, pk=unit_id, dispatch_items__dispatch__hospital=hospital)
    events = list(unit.movements.all()) + list(unit.journey_events.all())
    events.sort(key=lambda event: event.created_at)
    return render(request, "tracking/journey.html", _context(request.user.role, unit=unit, events=events))


@role_required("blood_bank")
@require_POST
def add_journey_event(request, unit_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        record_journey_event(unit_id, bank, request.user, request.POST.get("event", ""), request.POST.get("description", ""))
        messages.success(request, "Journey update recorded.")
    except (ValidationError, BloodUnit.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Unit is not owned by this bank.")
    return redirect("inventory:list")
