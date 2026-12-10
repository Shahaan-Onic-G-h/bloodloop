from datetime import timedelta
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import Status
from apps.inventory.models import BloodUnit
from apps.reports.services import get_setting


@role_required("blood_bank")
def rescue_dashboard(request):
    if not request.user.is_verified: raise PermissionDenied
    bank = get_object_or_404(BloodBank, user=request.user)
    today = timezone.localdate()
    window = int(get_setting("expiry_alert_window_days", request.user.is_demo) or 7)
    units = bank.units.filter(status=Status.AVAILABLE, expiry_date__gte=today, expiry_date__lte=today + timedelta(days=window)).order_by("expiry_date")
    return render(request, "expiry/rescue.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"], "units": units, "window": window})
