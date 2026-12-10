from datetime import date
from math import asin, cos, radians, sin, sqrt

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import audit
from apps.compatibility.rules import compatible
from apps.donors.models import DonorProfile
from apps.inventory.choices import Status
from apps.inventory.models import BloodUnit
from apps.notifications.services import notify
from .models import EmergencyDonorOffer


def match_inventory(request_obj):
    """Inventory is ranked before donor contacts are considered."""
    demo = request_obj.is_demo
    candidates = BloodUnit.objects.filter(status=Status.AVAILABLE, expiry_date__gte=date.today(),
        is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo, bank__user__is_verified=True, bank__user__is_active=True,
        component=request_obj.component).select_related("bank")
    result = []
    for unit in candidates:
        if compatible(unit.blood_group, request_obj.blood_group, request_obj.component):
            same_city = bool(unit.bank.city and request_obj.hospital.city and unit.bank.city.casefold() == request_obj.hospital.city.casefold())
            coords = (unit.bank.latitude, unit.bank.longitude, request_obj.hospital.latitude, request_obj.hospital.longitude)
            km = None
            if all(value is not None for value in coords):
                lat1, lon1, lat2, lon2 = map(lambda value: radians(float(value)), coords)
                dlat, dlon = lat2 - lat1, lon2 - lon1
                h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
                km = round(6371 * 2 * asin(sqrt(h)), 1)
            result.append({"unit": unit, "same_group": unit.blood_group == request_obj.blood_group,
                "same_city": same_city, "distance_km": km, "has_distance": km is not None,
                "travel_minutes": round(km / 40 * 60) if km is not None else None})
    return sorted(result, key=lambda row: (not row["same_group"], row["distance_km"] is None,
        row["distance_km"] if row["distance_km"] is not None else 10**9, row["unit"].expiry_date))


def donor_candidates(request_obj):
    """Rank contact opt-ins only; clinical donation eligibility is unverified."""
    demo = request_obj.is_demo
    profiles = DonorProfile.objects.filter(is_demo=demo, user__is_demo=demo, user__role="donor", user__is_active=True,
        emergency_opt_in=True, available_to_contact=True).select_related("user")
    prior = set(request_obj.donor_offers.values_list("donor_id", flat=True))
    result = []
    for profile in profiles:
        if profile.user_id in prior or not compatible(profile.blood_group, request_obj.blood_group, "rbc"):
            continue
        same_city = bool(profile.city and request_obj.hospital.city and profile.city.casefold() == request_obj.hospital.city.casefold())
        result.append({"profile": profile, "same_group": profile.blood_group == request_obj.blood_group,
            "same_city": same_city, "rank": (not (profile.blood_group == request_obj.blood_group), not same_city)})
    return sorted(result, key=lambda row: row["rank"])


@transaction.atomic
def request_donor_contact(request_id, donor_id, hospital, user):
    from apps.blood_requests.models import BloodRequest
    request_obj = BloodRequest.objects.select_for_update().get(pk=request_id, hospital=hospital)
    if any(flag != hospital.is_demo for flag in (user.is_demo, request_obj.is_demo)):
        raise ValidationError("Simulation and operational emergency requests cannot be mixed.")
    if user.role != "hospital" or not user.is_verified or user.hospital.pk != hospital.pk:
        raise ValidationError("Only verified hospital staff may make donor contact requests.")
    if request_obj.urgency != "emergency" or request_obj.status not in (BloodRequest.Status.OPEN, BloodRequest.Status.PARTIAL):
        raise ValidationError("Donor matching is available only for open emergency requests.")
    if request_obj.component != "rbc":
        raise ValidationError("Donor contact matching is limited to red-cell requests in this simulation.")
    profile = DonorProfile.objects.select_related("user").filter(pk=donor_id, user__is_active=True,
        is_demo=request_obj.is_demo, user__is_demo=request_obj.is_demo,
        emergency_opt_in=True, available_to_contact=True).first()
    if not profile or not compatible(profile.blood_group, request_obj.blood_group, "rbc"):
        raise ValidationError("This donor is not an opted-in compatible red-cell contact candidate.")
    offer, created = EmergencyDonorOffer.objects.get_or_create(request=request_obj, donor=profile.user,
        defaults={"requested_by": user})
    if not created and offer.status != EmergencyDonorOffer.Status.PENDING:
        raise ValidationError("This donor has already responded to this request.")
    audit("emergency.donor_contact_requested", user, offer, details={"request_id": request_obj.pk})
    notify(profile.user, "Emergency contact request", "A verified hospital requests that you accept or decline contact. Your details remain private until you accept.", "/dashboard/donor/emergency-offers/")
    return offer


@transaction.atomic
def respond_to_offer(offer_id, donor, decision):
    offer = EmergencyDonorOffer.objects.select_for_update().select_related("request", "request__hospital").get(pk=offer_id, donor=donor)
    if offer.status != EmergencyDonorOffer.Status.PENDING or decision not in ("accept", "decline"):
        raise ValidationError("This donor contact request is no longer pending.")
    offer.status = EmergencyDonorOffer.Status.ACCEPTED if decision == "accept" else EmergencyDonorOffer.Status.DECLINED
    offer.responded_at = timezone.now()
    offer.save(update_fields=["status", "responded_at"])
    audit(f"emergency.donor_contact_{decision}d", donor, offer)
    notify(offer.request.hospital.user, "Emergency donor contact response",
        f"A contact request was {offer.get_status_display().lower()} for emergency request {offer.request_id}.",
        f"/dashboard/hospital/emergency-requests/{offer.request_id}/matches/")
    return offer
