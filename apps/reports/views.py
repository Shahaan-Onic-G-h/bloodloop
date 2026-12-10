import csv
from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.blood_requests.models import BloodRequest
from apps.donations.models import DonationAppointment
from apps.hospitals.models import Hospital
from apps.inventory.choices import Status
from apps.inventory.models import BloodUnit
from apps.blood_exchange.models import ExchangeRequest
from .models import SystemSetting
from .services import update_setting, get_setting
from django.core.exceptions import ValidationError


REPORTS = ("stock", "requests", "donations", "expiry", "exchanges")


@login_required
def admin_settings(request):
    if request.user.role != "admin": raise PermissionDenied
    keys = {"expiry_alert_window_days": "Expiry alert window in days", "low_stock_threshold": "Low stock threshold in units"}
    if request.method == "POST":
        for key in keys:
            try:
                update_setting(key, request.POST.get(key, ""), request.user)
                messages.success(request, f"{keys[key]} saved.")
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
    return render(request, "reports/settings.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "settings": [(k, v, get_setting(k, request.user.is_demo)) for k, v in keys.items()]})


def _rows(user, report):
    role = user.role
    demo = user.is_demo
    if role == "blood_bank":
        bank = BloodBank.objects.get(user=user)
    if role == "hospital":
        hospital = Hospital.objects.get(user=user)
    if report == "stock":
        qs = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo)
        qs = qs.filter(bank=bank) if role == "blood_bank" else qs.filter(bank__user__is_verified=True) if role == "admin" else qs.filter(request_match__request__hospital=hospital, request_match__request__is_demo=demo)
        return [[u.unit_code, u.blood_group, u.get_component_display(), u.get_status_display(), u.expiry_date.isoformat(), u.bank.name] for u in qs.select_related("bank").order_by("expiry_date")]
    if report == "requests":
        qs = BloodRequest.objects.filter(is_demo=demo, hospital__is_demo=demo, hospital__user__is_demo=demo)
        qs = qs.filter(hospital=hospital) if role == "hospital" else qs.filter(matches__bank=bank).distinct() if role == "blood_bank" else qs
        return [[r.pk, r.patient_reference, r.blood_group, r.component, r.units_requested, r.get_status_display(), r.needed_by.isoformat(), r.hospital.name] for r in qs.select_related("hospital").order_by("-created_at")]
    if report == "donations":
        qs = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo)
        if role == "blood_bank": qs = qs.filter(bank=bank)
        return [[u.unit_code, u.collected_on.isoformat(), u.blood_group, u.get_component_display(), u.bank.name] for u in qs.select_related("bank").order_by("-collected_on")]
    if report == "expiry":
        today = timezone.localdate()
        qs = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, expiry_date__gte=today, expiry_date__lte=today + timedelta(days=30))
        if role == "blood_bank": qs = qs.filter(bank=bank)
        elif role == "hospital": qs = qs.filter(request_match__request__hospital=hospital, request_match__request__is_demo=demo)
        else: qs = qs.filter(bank__user__is_verified=True)
        return [[u.unit_code, u.blood_group, u.get_component_display(), u.expiry_date.isoformat(), u.bank.name] for u in qs.select_related("bank").order_by("expiry_date")]
    if report == "exchanges":
        if role == "hospital": return []
        qs = ExchangeRequest.objects.filter(is_demo=demo, offer__is_demo=demo, requester_bank__is_demo=demo)
        if role == "blood_bank": qs = qs.filter(offer__bank=bank) | qs.filter(requester_bank=bank)
        return [[x.pk, x.offer.bank.name, x.requester_bank.name, x.get_status_display(), x.created_at.isoformat()] for x in qs.select_related("offer__bank", "requester_bank").order_by("-created_at")]
    return []


@login_required
def reports_home(request):
    role = request.user.role
    if role not in ("admin", "blood_bank", "hospital"):
        raise PermissionDenied
    return render(request, "reports/home.html", {"role": role, "sidebar": SIDEBAR[role], "reports": REPORTS})


@login_required
def export_report(request, report, fmt):
    if request.user.role not in ("admin", "blood_bank", "hospital") or report not in REPORTS or fmt not in ("csv", "pdf"):
        raise PermissionDenied
    rows = _rows(request.user, report)
    headers = {"stock": ["unit", "group", "component", "status", "expiry", "bank"],
        "requests": ["id", "patient_case_reference", "group", "component", "units", "status", "needed_by", "hospital"],
        "donations": ["unit", "date", "group", "component", "bank"],
        "expiry": ["unit", "group", "component", "expiry", "bank"],
        "exchanges": ["id", "offering_bank", "requesting_bank", "status", "created"]}[report]
    if fmt == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="bloodloop-{report}.csv"'
        writer = csv.writer(response); writer.writerow(headers); writer.writerows(rows)
        return response
    from io import BytesIO
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    output = BytesIO(); pdf = canvas.Canvas(output, pagesize=letter)
    width, height = letter; y = height - 50
    pdf.setFont("Helvetica-Bold", 16); pdf.drawString(40, y, f"BLOODLOOP {report.title()} Report"); y -= 28
    pdf.setFont("Helvetica", 8)
    pdf.drawString(40, y, " | ".join(headers)); y -= 18
    for row in rows:
        line = " | ".join(str(value) for value in row)
        pdf.drawString(40, y, line[:125]); y -= 13
        if y < 45:
            pdf.showPage(); y = height - 45; pdf.setFont("Helvetica", 8)
    if not rows: pdf.drawString(40, y, "No data yet.")
    pdf.save(); response = HttpResponse(output.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="bloodloop-{report}.pdf"'
    return response
