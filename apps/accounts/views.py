from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, TemplateView

from .forms import LoginForm, RegisterForm
from .models import User
from .permissions import role_required


def forbidden(request, exception=None):
    user = request.user
    role = getattr(user, "role", None) if user.is_authenticated else None
    dashboard_names = {
        "admin": "accounts:admin",
        "hospital": "accounts:hospital",
        "blood_bank": "accounts:blood_bank",
        "donor": "accounts:donor",
    }
    dashboard_url = reverse(dashboard_names[role]) if role in dashboard_names else reverse("accounts:login")
    if role == "hospital" and not user.is_verified:
        access_message = "Your hospital account is awaiting verification before request tools are available."
    elif request.path.startswith("/dashboard/hospital/requests/"):
        access_message = "Blood requests can be created by verified hospital accounts. Sign in with a hospital account to create a request."
    else:
        access_message = "This page is restricted to another role or a verified institution."
    return render(request, "errors/403.html", {
        "role_label": user.get_role_display() if role else "Guest",
        "dashboard_url": dashboard_url,
        "access_message": access_message,
        "authenticated": user.is_authenticated,
    }, status=403)

FEATURES = [
    ("bi-bullseye", "Smart Blood Matching", "Search participating banks for potentially suitable stock by group, component, location and status.", "inventory:find"),
    ("bi-hourglass-split", "Blood Expiry Rescue", "Flag units nearing expiry and route them to permitted transfers before they are wasted.", "expiry_rescue:home"),
    ("bi-broadcast-pin", "Emergency Blood Radar", "Map nearby banks with potentially available stock when every minute counts.", "emergency:radar"),
    ("bi-graph-up-arrow", "Demand Prediction", "Forecast demand from request history to spot likely shortages early.", "forecasting:analytics"),
    ("bi-arrow-left-right", "Smart Blood Exchange", "Banks offer surplus and request stock through an approval-based transfer.", "blood_exchange:home"),
    ("bi-droplet-half", "Rare Blood Group Network", "A verified registry of donors with rare groups and phenotypes.", "donors:rare_search"),
    ("bi-signpost-split", "Blood Journey Tracking", "Follow each unit from collection to final disposition.", "tracking:bank"),
    ("bi-exclamation-octagon", "Disaster Mode", "A coordination dashboard for floods, accidents and mass-casualty events.", "emergency:disaster"),
    ("bi-person-vcard", "Digital Donor Passport", "Verified donation history, appointments, certificates and achievements.", "donors:passport"),
    ("bi-bar-chart-line", "Analytics Dashboard", "Stock, requests, donations, expiry alerts and forecasts in one view.", "forecasting:analytics"),
]
JOURNEY = [
    ("Collection", "Donation is registered against a verified donor."),
    ("Testing", "Results are recorded by qualified staff."),
    ("Processing", "Whole blood is separated into components."),
    ("Storage", "Each unit is logged with its location and expiry."),
    ("Dispatch", "Reserved units leave with a tracked movement."),
    ("Receipt", "The hospital confirms what arrived."),
]
ROLES = [
    ("bi-heart-pulse", "Donors", "Book appointments, keep a digital passport, receive certificates."),
    ("bi-hospital", "Hospitals", "Find stock, raise routine or emergency requests, track dispatch."),
    ("bi-building", "Blood banks", "Run inventory, testing, expiry monitoring and inter-bank exchange."),
    ("bi-shield-check", "Administrators", "Verify institutions, monitor the network, review audit logs."),
]
BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]

# Sidebar: (icon, label, URL name)
SIDEBAR = {
    "donor": [("bi-speedometer2", "Dashboard", "accounts:donor"), ("bi-bar-chart-line", "Analytics", "forecasting:analytics"), ("bi-person", "Profile", "donors:profile"), ("bi-clipboard-check", "Eligibility self-check", "donations:eligibility"), ("bi-clock-history", "Donation history", "donors:history"),
              ("bi-calendar-check", "Appointments", "donations:appointments"), ("bi-person-vcard", "Digital passport", "donors:passport"), ("bi-droplet-half", "Rare donor network", "donors:rare"), ("bi-heart-pulse", "Emergency contact requests", "smart_matching:offers"), ("bi-bell", "Notifications", "notifications:inbox")],
    "hospital": [("bi-speedometer2", "Dashboard", "accounts:hospital"), ("bi-bar-chart-line", "Analytics", "forecasting:analytics"), ("bi-plus-circle", "Create blood request", "blood_requests:create"), ("bi-broadcast-pin", "Emergency radar", "emergency:radar"),
                 ("bi-journal-text", "Request history", "blood_requests:history"), ("bi-truck", "Track dispatch", "tracking:hospital"), ("bi-building", "Hospital profile", "hospitals:profile"), ("bi-file-earmark-text", "Reports", "reports:home")],
    "blood_bank": [("bi-speedometer2", "Dashboard", "accounts:blood_bank"), ("bi-bar-chart-line", "Analytics", "forecasting:analytics"), ("bi-people", "Donor management", "donors:rare_search"), ("bi-droplet", "Register donation", "inventory:add"),
                   ("bi-box-seam", "Blood inventory", "inventory:list"), ("bi-building", "Bank profile", "inventory:profile"), ("bi-clipboard2-pulse", "Testing records", "inventory:testing"), ("bi-inboxes", "Network requests", "blood_requests:bank"), ("bi-people", "Donation appointments", "donations:bank_appointments"), ("bi-thermometer-half", "Cold-chain monitoring", "cold_chain:dashboard"), ("bi-hourglass-split", "Expiry rescue", "expiry_rescue:home"), ("bi-speedometer2", "Expiry risk scoring", "intelligence:expiry"), ("bi-arrow-left-right", "Redistribution planner", "intelligence:redistribution"),
                   ("bi-arrow-left-right", "Blood exchange", "blood_exchange:home"), ("bi-truck", "Dispatch", "tracking:bank"), ("bi-exclamation-octagon", "Disaster mode", "emergency:disaster"), ("bi-file-earmark-text", "Reports", "reports:home")],
    "admin": [("bi-speedometer2", "Command centre", "accounts:admin"), ("bi-bar-chart-line", "Analytics", "forecasting:analytics"), ("bi-patch-check", "Verification", "accounts:verify"), ("bi-people", "User management", "accounts:manage_users"),
              ("bi-box-seam", "Inventory monitoring", "accounts:inventory_monitor"), ("bi-droplet-half", "Rare donor registry", "donors:rare_search"), ("bi-arrow-left-right", "Exchange approvals", "blood_exchange:admin"), ("bi-exclamation-octagon", "Emergencies", "emergency:disaster"), ("bi-map", "Regional map", "emergency:regional"),
              ("bi-graph-up-arrow", "AI forecasting", "forecasting:admin"), ("bi-signpost-split", "Donation camp recommender", "intelligence:camps"), ("bi-arrow-left-right", "Redistribution planner", "intelligence:redistribution"), ("bi-journal-check", "Audit logs", "audit:list"), ("bi-gear", "Settings", "reports:settings")],
}


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(features=FEATURES, journey=JOURNEY, roles=ROLES, blood_groups=BLOOD_GROUPS)
        return ctx


class BloodloopLogin(LoginView):
    form_class = LoginForm
    template_name = "auth/login.html"
    redirect_authenticated_user = True


class RegisterView(CreateView):
    form_class = RegisterForm
    template_name = "auth/register.html"

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        if not user.is_verified:
            messages.info(self.request, "Account created. An administrator must verify your institution before you can use all features.")
        else:
            messages.success(self.request, "Welcome to BLOODLOOP.")
        return redirect("accounts:dashboard")


@login_required
def dashboard_redirect(request):
    return redirect(f"accounts:{request.user.role}")


def _render(request, role, extra=None):
    ctx = {"role": role, "sidebar": SIDEBAR[role], "summary": {}, "recent_rows": []}
    from django.utils import timezone
    from datetime import timedelta
    from apps.inventory.choices import Status
    if role == "blood_bank":
        from apps.bloodbanks.models import BloodBank
        from apps.blood_requests.models import BloodRequest
        from apps.inventory.models import BloodUnit, InventoryMovement
        bank = BloodBank.objects.filter(user=request.user).first()
        if bank:
            today = timezone.localdate()
            ctx["summary"] = {"Available units": bank.units.filter(is_demo=False, status=Status.AVAILABLE, expiry_date__gte=today).count(),
                "Sample available units": bank.units.filter(is_demo=True, status=Status.AVAILABLE, expiry_date__gte=today).count(),
                "Expiring in 7 days": bank.units.filter(is_demo=False, status=Status.AVAILABLE, expiry_date__range=(today, today + timedelta(days=7))).count(),
                "Open network requests": BloodRequest.objects.filter(is_demo=False, status__in=["open", "partial"]).count(),
                "Sample open requests": BloodRequest.objects.filter(is_demo=True, status__in=["open", "partial"]).count(),
                "Quarantined units": bank.units.filter(is_demo=False, status=Status.QUARANTINED).count()}
            ctx["recent_rows"] = InventoryMovement.objects.filter(unit__bank=bank).select_related("unit").order_by("-created_at")[:8]
    elif role == "hospital":
        from apps.blood_requests.models import BloodRequest
        from apps.hospitals.models import Hospital
        hospital = Hospital.objects.filter(user=request.user).first()
        if hospital:
            requests = BloodRequest.objects.filter(hospital=hospital).order_by("-created_at")
            ctx["summary"] = {"Open requests": requests.filter(is_demo=False, status__in=["open", "partial"]).count(),
                "Sample open requests": requests.filter(is_demo=True, status__in=["open", "partial"]).count(),
                "Emergency requests": requests.filter(is_demo=False, urgency="emergency", status__in=["open", "partial"]).count(),
                "Requests fulfilled": requests.filter(is_demo=False, status="fulfilled").count()}
            ctx["recent_rows"] = requests[:8]
    elif role == "donor":
        from apps.donations.models import DonationAppointment
        from apps.inventory.models import BloodUnit
        today = timezone.now()
        ctx["summary"] = {"Recorded donations": BloodUnit.objects.filter(donor=request.user, is_demo=False).count(),
                "Sample donation records": BloodUnit.objects.filter(donor=request.user, is_demo=True).count(),
            "Upcoming appointments": DonationAppointment.objects.filter(donor=request.user, is_demo=False, status__in=["pending", "approved"], appointment_at__gte=today).count(),
            "Pending contact requests": request.user.emergency_offers.filter(status="pending").count()}
        ctx["recent_rows"] = DonationAppointment.objects.filter(donor=request.user).select_related("bank").order_by("-appointment_at")[:8]
    ctx.update(extra or {})
    return render(request, "dashboard/dashboard.html", ctx)


@role_required("donor")
def donor_dashboard(request):
    return _render(request, "donor")


@role_required("hospital")
def hospital_dashboard(request):
    return _render(request, "hospital")


@role_required("blood_bank")
def blood_bank_dashboard(request):
    return _render(request, "blood_bank")


@role_required("admin")
def admin_dashboard(request):
    demo = request.user.is_demo
    counts = {label: User.objects.filter(role=v, is_demo=demo).count() for v, label in User.Role.choices}
    pending = User.objects.filter(role__in=["hospital", "blood_bank"], is_demo=demo, is_verified=False, is_active=True).count()
    from apps.inventory.models import BloodUnit
    from apps.inventory.choices import Status
    from apps.blood_requests.models import BloodRequest
    from apps.emergency.models import EmergencyEvent
    from apps.tracking.models import BloodDispatch
    stats = {"available_units": BloodUnit.objects.filter(is_demo=demo, status=Status.AVAILABLE, expiry_date__gte=timezone.localdate(), bank__is_demo=demo, bank__user__is_demo=demo, bank__user__is_verified=True, bank__user__is_active=True).count(),
             "open_requests": BloodRequest.objects.filter(is_demo=demo, hospital__is_demo=demo, status__in=["open", "partial"]).count(),
             "open_emergencies": EmergencyEvent.objects.filter(is_demo=demo, status="open").count(),
             "completed_transfers": BloodDispatch.objects.filter(is_demo=demo, hospital__is_demo=demo, bank__is_demo=demo, receipt__isnull=False).count(),
             "Sample records": BloodUnit.objects.filter(is_demo=demo).count() + BloodRequest.objects.filter(is_demo=demo).count() + EmergencyEvent.objects.filter(is_demo=demo).count()}
    from apps.audit.models import AuditLog
    return _render(request, "admin", {"counts": counts, "pending": pending, "stats": stats,
        "recent_rows": AuditLog.objects.filter(is_demo=demo).select_related("user").order_by("-created_at")[:8]})


@role_required("admin")
def verification_list(request):
    users = User.objects.filter(role__in=["hospital", "blood_bank"], is_demo=request.user.is_demo, is_verified=False, is_active=True).order_by("created_at")
    return _render(request, "admin", {"verify_users": users, "verify_page": True})


@role_required("admin")
@require_POST
def verification_action(request, pk):
    from .services import decide_verification
    try:
        user = decide_verification(pk, request.user, request.POST.get("action", ""), request=request)
    except (ValidationError, User.DoesNotExist):
        raise PermissionDenied
    messages.success(request, f"{user.first_name} verification decision recorded.")
    return redirect("accounts:verify")
