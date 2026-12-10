from datetime import date
from math import asin, cos, radians, sin, sqrt
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.blood_requests.forms import BloodRequestForm
from apps.donors.models import DonorProfile
from apps.hospitals.models import Hospital
from apps.inventory.choices import BloodGroup, Component, Status
from apps.inventory.models import BloodUnit
from .models import EmergencyEvent
from .services import broadcast_event, create_event


def distance_km(lat1, lon1, lat2, lon2):
    p1, p2 = radians(float(lat1)), radians(float(lat2))
    dlat, dlon = p2-p1, radians(float(lon2)-float(lon1))
    a = sin(dlat/2)**2 + cos(p1)*cos(p2)*sin(dlon/2)**2
    return 6371 * 2 * asin(sqrt(a))


@role_required("hospital")
def radar(request):
    if not request.user.is_verified:
        raise PermissionDenied("Your hospital must be verified to use the emergency radar.")
    try:
        hospital = request.user.hospital
    except Hospital.DoesNotExist:
        raise PermissionDenied("Hospital profile is missing.")
    group = request.GET.get("group", "") if request.GET.get("group", "") in BloodGroup.values else ""
    component = request.GET.get("component", "") if request.GET.get("component", "") in Component.values else ""
    try:
        radius = min(500, max(1, float(request.GET.get("radius", "100"))))
    except ValueError:
        radius = 100
    demo = hospital.is_demo
    banks = BloodBank.objects.filter(is_demo=demo, user__is_demo=demo, user__is_verified=True, user__is_active=True).select_related("user")
    markers = []
    for bank in banks:
        stock = bank.units.filter(is_demo=demo, status=Status.AVAILABLE, expiry_date__gte=date.today())
        if group: stock = stock.filter(blood_group=group)
        if component: stock = stock.filter(component=component)
        count = stock.count()
        if not count: continue
        dist = distance_km(hospital.latitude, hospital.longitude, bank.latitude, bank.longitude) if hospital.latitude and hospital.longitude and bank.latitude and bank.longitude else None
        if dist is not None and dist > radius: continue
        markers.append({"id": bank.pk, "name": bank.name, "city": bank.city, "count": count,
            "lat": float(bank.latitude) if bank.latitude else None, "lon": float(bank.longitude) if bank.longitude else None,
            "distance": round(dist, 1) if dist is not None else None})
    markers.sort(key=lambda item: item["distance"] if item["distance"] is not None else 1e9)
    return render(request, "emergency/radar.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"], "markers_json": markers,
        "groups": BloodGroup, "components": Component, "selected_group": group, "selected_component": component, "radius": radius})


@role_required("hospital")
@require_POST
def ask_bank(request, bank_id):
    if not request.user.is_verified: raise PermissionDenied
    hospital = get_object_or_404(Hospital, user=request.user)
    bank = get_object_or_404(BloodBank, pk=bank_id, is_demo=hospital.is_demo, user__is_demo=hospital.is_demo, user__is_verified=True, user__is_active=True)
    form = BloodRequestForm(request.POST)
    if form.is_valid():
        from apps.blood_requests.services import create_blood_request
        fields = dict(form.cleaned_data)
        fields["urgency"] = "emergency"
        fields["is_demo"] = hospital.is_demo
        fields["notes"] = (fields.get("notes", "") + f" [Radar inquiry to bank {bank.pk}]")[:500]
        try:
            item = create_blood_request(hospital, request.user, **fields)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("emergency:radar")
        from apps.audit.services import audit
        from apps.notifications.services import notify
        audit("emergency.radar_request", request.user, item, request=request, details={"bank_id": bank.pk})
        notify(bank.user, "Emergency blood request", f"{hospital.name} sent an emergency blood request.", "/dashboard/bank/requests/")
        messages.success(request, f"Emergency request sent to the network. The selected bank is {bank.name}; clinical review is required.")
        return redirect("blood_requests:history")
    messages.error(request, "Please check blood group, component, quantity and required time.")
    return redirect("emergency:radar")


@role_required("admin", "blood_bank")
def disaster_dashboard(request):
    demo = request.user.is_demo
    events = EmergencyEvent.objects.filter(is_demo=demo).order_by("-created_at")
    stock = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo, bank__user__is_verified=True, status=Status.AVAILABLE).values("bank__city", "blood_group", "component").annotate(units=Count("id")).order_by("bank__city", "blood_group")
    return render(request, "emergency/disaster.html", {"role": request.user.role, "sidebar": SIDEBAR[request.user.role], "events": events, "stock": stock, "event_types": EmergencyEvent.EventType})


@role_required("admin")
@require_POST
def create_event_view(request):
    try:
        create_event(request.user, request.POST.get("event_type", ""), request.POST.get("region", ""), request.POST.get("description", ""))
        messages.success(request, "Emergency event opened.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("emergency:disaster")


@role_required("admin")
@require_POST
def broadcast(request, event_id):
    try:
        broadcast_event(event_id, request.user)
        messages.success(request, "Emergency alert broadcast to verified banks and opted-in donors.")
    except (ValidationError, EmergencyEvent.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Event is no longer open.")
    return redirect("emergency:disaster")


@role_required("admin")
def regional_map(request):
    demo = request.user.is_demo
    banks = BloodBank.objects.filter(is_demo=demo, user__is_demo=demo, user__is_verified=True, user__is_active=True).select_related("user")
    markers = []
    for bank in banks:
        stock = list(bank.units.filter(is_demo=demo, status=Status.AVAILABLE).values("blood_group", "component").annotate(units=Count("id")))
        markers.append({"name": bank.name, "city": bank.city, "lat": float(bank.latitude) if bank.latitude else None,
            "lon": float(bank.longitude) if bank.longitude else None, "stock": stock})
    hospitals = Hospital.objects.filter(is_demo=demo, user__is_demo=demo, user__is_verified=True, user__is_active=True)
    hospital_markers = [{"name": hospital.name, "city": hospital.city,
        "lat": float(hospital.latitude) if hospital.latitude else None,
        "lon": float(hospital.longitude) if hospital.longitude else None} for hospital in hospitals]
    return render(request, "emergency/regional.html", {"role": "admin", "sidebar": SIDEBAR["admin"],
        "markers_json": markers, "hospitals_json": hospital_markers})
