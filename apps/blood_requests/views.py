from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital
from apps.inventory.choices import Status
from apps.compatibility.rules import compatible
from .forms import BloodRequestForm
from .models import BloodRequest, RequestMatch
from .services import approve_match, cancel_blood_request, create_blood_request, decline_match, reserve_unit, update_blood_request


def _hospital(request):
    if not request.user.is_verified:
        raise PermissionDenied("Your hospital must be verified before requesting blood.")
    try:
        return request.user.hospital
    except Hospital.DoesNotExist:
        raise PermissionDenied("Hospital profile is missing; contact an administrator.")


@role_required("hospital")
def create_request(request):
    hospital = _hospital(request)
    form = BloodRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_blood_request(hospital, request.user, **form.cleaned_data)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return render(request, "inventory/form.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"], "form": form, "title": "Create blood request"})
        messages.success(request, "Blood request submitted to the network. Staff review all matches for clinical suitability.")
        return redirect("blood_requests:history")
    return render(request, "inventory/form.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"], "form": form, "title": "Create blood request"})


@role_required("hospital")
def edit_request(request, request_id):
    hospital = _hospital(request)
    obj = get_object_or_404(BloodRequest, pk=request_id, hospital=hospital)
    if obj.status != BloodRequest.Status.OPEN or obj.matches.exists():
        messages.error(request, "Only open unmatched requests can be edited.")
        return redirect("blood_requests:history")
    form = BloodRequestForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        try:
            update_blood_request(obj.pk, hospital, request.user, **form.cleaned_data)
            messages.success(request, "Blood request updated.")
            return redirect("blood_requests:history")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    return render(request, "inventory/form.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"], "form": form, "title": "Edit blood request"})


@role_required("hospital")
@require_POST
def cancel_request(request, request_id):
    hospital = _hospital(request)
    try:
        cancel_blood_request(request_id, hospital, request.user)
        messages.success(request, "Request cancelled. Any reserved units were returned to available inventory.")
    except (ValidationError, BloodRequest.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Request not found.")
    return redirect("blood_requests:history")


@role_required("hospital")
def request_history(request):
    hospital = _hospital(request)
    rows = BloodRequest.objects.filter(hospital=hospital).prefetch_related("matches__unit", "matches__bank").order_by("-created_at")
    return render(request, "requests/history.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"], "rows": rows})


@role_required("blood_bank")
def bank_requests(request):
    if not request.user.is_verified:
        raise PermissionDenied("Your blood bank must be verified before reviewing requests.")
    bank = get_object_or_404(BloodBank, user=request.user)
    rows = BloodRequest.objects.filter(is_demo=request.user.is_demo, hospital__is_demo=request.user.is_demo,
        status__in=[BloodRequest.Status.OPEN, BloodRequest.Status.PARTIAL]).select_related("hospital").order_by("needed_by")
    stock = bank.units.filter(is_demo=bank.is_demo, status=Status.AVAILABLE, expiry_date__gte=timezone.localdate())
    rows = list(rows)
    for item in rows:
        candidates = stock.filter(component=item.component)
        if item.urgency == "emergency" and item.component == "rbc":
            item.suggested_units = [unit for unit in candidates if compatible(unit.blood_group, item.blood_group, item.component)]
        else:
            item.suggested_units = candidates.filter(blood_group=item.blood_group)
    return render(request, "requests/bank.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"], "rows": rows, "stock": stock})


@role_required("blood_bank")
@require_POST
def reserve(request, request_id, unit_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        reserve_unit(request_id, unit_id, bank, request.user)
        messages.success(request, "Unit reserved. Bank staff must approve the match before dispatch.")
    except (ValidationError, BloodRequest.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Request is no longer available.")
    return redirect("blood_requests:bank")


@role_required("blood_bank")
@require_POST
def approve(request, match_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        approve_match(match_id, bank, request.user)
        messages.success(request, "Request match approved.")
    except (ValidationError, RequestMatch.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Match is no longer available.")
    return redirect("tracking:bank")


@role_required("blood_bank")
@require_POST
def decline(request, match_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        decline_match(match_id, bank, request.user)
        messages.success(request, "Reservation declined and the unit returned to available stock.")
    except (ValidationError, RequestMatch.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Match is no longer available.")
    return redirect("tracking:bank")
