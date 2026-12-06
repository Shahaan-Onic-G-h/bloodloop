from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.blood_requests.models import BloodRequest
from apps.hospitals.models import Hospital
from .models import EmergencyDonorOffer
from .services import donor_candidates, match_inventory, request_donor_contact, respond_to_offer


@role_required("hospital")
def emergency_matches(request, request_id):
    if not request.user.is_verified:
        raise PermissionDenied("Verified hospital staff required.")
    hospital = get_object_or_404(Hospital, user=request.user)
    item = get_object_or_404(BloodRequest, pk=request_id, hospital=hospital)
    if item.urgency != "emergency":
        raise PermissionDenied("Emergency matching is limited to emergency requests.")
    offers = item.donor_offers.select_related("donor").order_by("-created_at")
    return render(request, "emergency/matches.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"],
        "item": item, "inventory_matches": match_inventory(item), "donor_candidates": donor_candidates(item),
        "offers": offers})


@role_required("hospital")
@require_POST
def request_contact(request, request_id, donor_profile_id):
    if not request.user.is_verified:
        raise PermissionDenied
    hospital = get_object_or_404(Hospital, user=request.user)
    try:
        request_donor_contact(request_id, donor_profile_id, hospital, request.user)
        messages.success(request, "Contact request sent. The donor must accept before contact information is revealed.")
    except (ValidationError, BloodRequest.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Emergency request not found.")
    return redirect("smart_matching:emergency", request_id=request_id)


@role_required("donor")
def donor_offers(request):
    offers = EmergencyDonorOffer.objects.filter(donor=request.user).select_related("request", "request__hospital").order_by("-created_at")
    return render(request, "emergency/donor_offers.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "offers": offers})


@role_required("donor")
@require_POST
def respond(request, offer_id):
    try:
        respond_to_offer(offer_id, request.user, request.POST.get("decision", ""))
        messages.success(request, "Your response was recorded. Contact details will be shared only if you accepted.")
    except (ValidationError, EmergencyDonorOffer.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Request not found.")
    return redirect("smart_matching:offers")
