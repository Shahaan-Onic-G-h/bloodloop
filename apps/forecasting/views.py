import json
from collections import Counter
from datetime import date, timedelta
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import render
from django.utils import timezone
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.blood_requests.models import BloodRequest
from apps.donors.models import DonorProfile
from apps.hospitals.models import Hospital
from apps.inventory.choices import BloodGroup, Status
from apps.inventory.models import BloodUnit
from apps.tracking.models import BloodDispatch
from apps.blood_exchange.models import ExchangeRequest
from .models import DemandPrediction


@login_required
def analytics(request):
    role = request.user.role
    demo = request.user.is_demo
    units = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo)
    requests = BloodRequest.objects.filter(is_demo=demo, hospital__is_demo=demo, hospital__user__is_demo=demo)
    if role == "blood_bank":
        bank = BloodBank.objects.get(user=request.user)
        units = units.filter(bank=bank)
        requests = requests.filter(matches__bank=bank).distinct()
    elif role == "hospital":
        hospital = Hospital.objects.get(user=request.user)
        requests = requests.filter(hospital=hospital)
        units = units.filter(request_match__request__hospital=hospital)
    elif role == "donor":
        units = units.filter(donor=request.user)
        requests = BloodRequest.objects.none()
    today = timezone.localdate()
    current = units.filter(status=Status.AVAILABLE, expiry_date__gte=today)
    by_group = list(current.values("blood_group").annotate(units=Count("id")).order_by("blood_group"))
    request_months = Counter()
    for row in requests.values_list("created_at", flat=True):
        month = timezone.localtime(row).strftime("%Y-%m")
        request_months[month] += 1
    donations = Counter()
    for row in units.values_list("collected_on", flat=True):
        donations[row.strftime("%Y-%m")] += 1
    months = sorted(set(request_months) | set(donations))
    expiry_count = units.filter(status=Status.AVAILABLE, expiry_date__gte=today, expiry_date__lte=today + timedelta(days=30)).count()
    if role == "blood_bank":
        completed = BloodDispatch.objects.filter(bank=bank, is_demo=demo, receipt__isnull=False).count()
        exchanges = ExchangeRequest.objects.filter(offer__bank=bank, is_demo=demo, status="approved").count() + ExchangeRequest.objects.filter(requester_bank=bank, is_demo=demo, status="approved").count()
    elif role == "hospital":
        completed = BloodDispatch.objects.filter(hospital=hospital, is_demo=demo, receipt__isnull=False).count()
        exchanges = 0
    elif role == "donor":
        completed = units.filter(status__in=["received", "discarded"]).count()
        exchanges = 0
    else:
        completed = BloodDispatch.objects.filter(is_demo=demo, receipt__isnull=False).count()
        exchanges = ExchangeRequest.objects.filter(is_demo=demo, status="approved").count()
    chart_data = {"groups": by_group, "months": months, "requests": [request_months[m] for m in months], "donations": [donations[m] for m in months]}
    return render(request, "analytics/dashboard.html", {"role": role, "sidebar": SIDEBAR[role], "chart_data": json.dumps(chart_data),
        "expiry_count": expiry_count, "completed": completed, "exchanges": exchanges, "has_data": bool(by_group or months)})


@login_required
def forecast_dashboard(request):
    if request.user.role != "admin":
        raise PermissionDenied
    rows = DemandPrediction.objects.select_related("bank").filter(bank__isnull=False,
        uses_demo_data=request.user.is_demo, bank__is_demo=request.user.is_demo).order_by("week_start", "blood_group", "component")
    latest_weeks = sorted(set(rows.values_list("week_start", flat=True)))[-4:]
    demo = request.user.is_demo
    stock = {(item["bank_id"], item["blood_group"], item["component"]): item["units"] for item in BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, status=Status.AVAILABLE, expiry_date__gte=timezone.localdate(), bank__user__is_verified=True).values("bank_id", "blood_group", "component").annotate(units=Count("id"))}
    data = []
    segments = {}
    for row in rows.filter(week_start__in=latest_weeks):
        key = (row.bank_id, row.blood_group, row.component)
        segments.setdefault(key, []).append(row)
    for (bank_id, group, component), segment_rows in segments.items():
        insufficient = any(row.insufficient_data for row in segment_rows)
        current_stock = stock.get((bank_id, group, component), 0)
        total = sum(row.predicted_units or 0 for row in segment_rows) if not insufficient else None
        latest = segment_rows[-1]
        data.append({"bank": segment_rows[-1].bank.name, "group": group, "component": component,
            "stock": current_stock, "insufficient": insufficient, "model_mae": latest.model_mae,
            "baseline_mae": latest.baseline_mae, "uses_demo_data": latest.uses_demo_data,
            "weeks": [{"week": r.week_start, "demand": r.predicted_units, "baseline": r.baseline_units} for r in segment_rows],
            "shortage": not insufficient and total > current_stock})
    return render(request, "analytics/forecast.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "groups": data})
