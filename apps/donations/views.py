from datetime import datetime
from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.inventory.models import BloodUnit
from .models import DonationAppointment, DonationCamp
from .services import book_appointment, complete_appointment, create_camp, decide_appointment


class CampForm(forms.ModelForm):
    class Meta:
        model = DonationCamp
        fields = ("name", "address", "city", "starts_at", "ends_at", "capacity")
        widgets = {"starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}), "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values(): field.widget.attrs["class"] = "form-control"


@role_required("donor")
def appointments(request):
    demo = request.user.is_demo
    banks = BloodBank.objects.filter(is_demo=demo, user__is_demo=demo, user__is_verified=True, user__is_active=True).order_by("name")
    camps = DonationCamp.objects.filter(is_demo=demo, bank__is_demo=demo, is_active=True,
        bank__user__is_verified=True, starts_at__gt=timezone.now()).select_related("bank")
    if request.method == "POST":
        bank = get_object_or_404(BloodBank, pk=request.POST.get("bank_id"), user__is_verified=True, user__is_active=True)
        camp = None
        if request.POST.get("camp_id"):
            camp = get_object_or_404(DonationCamp, pk=request.POST["camp_id"], bank=bank, is_active=True)
        try:
            at = datetime.fromisoformat(request.POST.get("appointment_at", ""))
            if timezone.is_naive(at): at = timezone.make_aware(at)
            book_appointment(request.user, bank, at, camp, request.POST.get("donor_note", ""))
            messages.success(request, "Appointment request sent to the blood bank for approval.")
            return redirect("donations:appointments")
        except (ValueError, ValidationError) as exc:
            messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Enter a valid appointment date and time.")
    rows = DonationAppointment.objects.filter(donor=request.user).select_related("bank", "camp").order_by("-appointment_at")
    return render(request, "donations/appointments.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "banks": banks, "camps": camps, "rows": rows})


@role_required("blood_bank")
def bank_appointments(request):
    if not request.user.is_verified: raise PermissionDenied
    bank = get_object_or_404(BloodBank, user=request.user)
    rows = DonationAppointment.objects.filter(bank=bank).select_related("donor", "camp").order_by("appointment_at")
    camps = DonationCamp.objects.filter(bank=bank)
    form = CampForm(request.POST or None)
    if request.method == "POST" and request.POST.get("form_kind") == "camp" and form.is_valid():
        try:
            create_camp(bank, request.user, **form.cleaned_data)
            messages.success(request, "Donation camp created.")
            return redirect("donations:bank_appointments")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    return render(request, "donations/bank_appointments.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"], "rows": rows, "camps": camps, "form": form})


@role_required("blood_bank")
@require_POST
def appointment_decision(request, appointment_id):
    bank = get_object_or_404(BloodBank, user=request.user)
    try:
        decide_appointment(appointment_id, bank, request.user, request.POST.get("action", ""), request.POST.get("staff_note", ""))
        messages.success(request, "Appointment updated.")
    except (ValidationError, DonationAppointment.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Appointment not found.")
    return redirect("donations:bank_appointments")


@role_required("blood_bank")
@require_POST
def appointment_complete(request, appointment_id):
    bank = get_object_or_404(BloodBank, user=request.user)
    try:
        complete_appointment(appointment_id, bank, request.user, request.POST.get("unit_id", ""))
        messages.success(request, "Donation linked and appointment completed.")
    except (ValidationError, DonationAppointment.DoesNotExist, BloodUnit.DoesNotExist):
        messages.error(request, "Could not complete this appointment. Verify that the unit belongs to this donor and bank.")
    return redirect("donations:bank_appointments")


@role_required("donor")
def eligibility_check(request):
    return render(request, "donations/eligibility.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "submitted": request.method == "POST"})


@role_required("donor")
def certificate(request, unit_id):
    from reportlab.pdfgen import canvas
    unit = get_object_or_404(BloodUnit, pk=unit_id, donor=request.user)
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="donation-{unit.unit_code}.pdf"'
    pdf = canvas.Canvas(response)
    pdf.setTitle("BLOODLOOP Donation Record")
    pdf.setFont("Helvetica-Bold", 20); pdf.drawString(72, 740, "BLOODLOOP Donation Record")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(72, 700, f"Donor: {request.user.get_full_name() or request.user.username}")
    pdf.drawString(72, 675, f"Recorded donation date: {unit.collected_on}")
    pdf.drawString(72, 650, f"Blood bank: {unit.bank.name}")
    pdf.drawString(72, 625, f"Record reference: {unit.unit_code}")
    pdf.drawString(72, 570, "This document confirms the donation record in BLOODLOOP.")
    pdf.drawString(72, 550, "It is not a medical fitness or transfusion certificate.")
    pdf.save()
    return response
