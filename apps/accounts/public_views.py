from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone
from .forms import ContactForm
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import Status


def about(request):
    return render(request, "public/about.html")


def become_donor(request):
    return render(request, "public/become_donor.html")


def bank_directory(request):
    demo = bool(request.user.is_authenticated and request.user.is_demo)
    banks = BloodBank.objects.filter(is_demo=demo, user__is_demo=demo, user__is_verified=True, user__is_active=True).annotate(available_units=Count("units", filter=Q(units__is_demo=demo, units__status=Status.AVAILABLE, units__expiry_date__gte=timezone.localdate()))).order_by("name")
    markers = [{"name": b.name, "city": b.city, "address": b.address, "phone": b.phone,
        "lat": float(b.latitude) if b.latitude else None, "lon": float(b.longitude) if b.longitude else None,
        "available": b.available_units} for b in banks]
    return render(request, "public/banks.html", {"banks": banks, "markers_json": markers})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        recipients = [email for _, email in settings.ADMINS]
        send_mail(f"BLOODLOOP contact: {item.subject}", f"From: {item.name} <{item.email}>\n\n{item.message}",
                  settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)
        from apps.audit.services import audit
        audit("contact.received", obj=item, request=request)
        messages.success(request, "Your message has been sent to the BLOODLOOP team.")
        return redirect("accounts:contact")
    return render(request, "public/contact.html", {"form": form})
