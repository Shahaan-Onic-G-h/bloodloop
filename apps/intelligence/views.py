from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from .services import donation_camp_recommendations, expiry_risk, redistribution_recommendations


@role_required("blood_bank")
def expiry_dashboard(request):
    if not request.user.is_verified:
        raise PermissionDenied("Verified bank staff required.")
    bank = BloodBank.objects.get(user=request.user)
    rows = expiry_risk(bank.units.all(), include_demo=bank.is_demo)
    return render(request, "intelligence/expiry.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"], "rows": rows})


@role_required("admin", "blood_bank")
def redistribution_dashboard(request):
    if request.user.role == "blood_bank" and not request.user.is_verified:
        raise PermissionDenied("Verified bank staff required.")
    rows = redistribution_recommendations(include_demo=request.user.is_demo)
    if request.user.role == "blood_bank":
        bank = BloodBank.objects.get(user=request.user)
        rows = [row for row in rows if row["from_bank"].pk == bank.pk or row["to_bank"].pk == bank.pk]
    return render(request, "intelligence/redistribution.html", {"role": request.user.role,
        "sidebar": SIDEBAR[request.user.role], "rows": rows})


@role_required("admin")
def camp_recommender(request):
    rows = donation_camp_recommendations(include_demo=request.user.is_demo)
    start_date = timezone.localdate() + timedelta(days=14)
    return render(request, "intelligence/camps.html", {"role": "admin", "sidebar": SIDEBAR["admin"],
        "rows": rows, "suggested_start": start_date})
