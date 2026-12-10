from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import Status
from apps.inventory.models import BloodUnit
from .models import User
from .services import set_user_active


@role_required("admin")
def manage_users(request):
    query = request.GET.get("q", "")[:100]
    users = User.objects.filter(is_demo=request.user.is_demo).order_by("-created_at")
    if query:
        users = users.filter(username__icontains=query) | users.filter(email__icontains=query)
    return render(request, "admin/users.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "users": users[:500], "q": query})


@role_required("admin")
@require_POST
def user_status(request, user_id):
    try:
        user = set_user_active(user_id, request.user, request.POST.get("active") == "1")
        messages.success(request, f"Account {user.username} updated.")
    except (ValidationError, User.DoesNotExist):
        raise PermissionDenied
    return redirect("accounts:manage_users")


@role_required("admin")
def inventory_monitor(request):
    rows = BloodUnit.objects.filter(is_demo=request.user.is_demo, bank__is_demo=request.user.is_demo).select_related("bank").order_by("expiry_date")
    if request.GET.get("bank"):
        rows = rows.filter(bank_id=request.GET["bank"])
    if request.GET.get("status") in Status.values:
        rows = rows.filter(status=request.GET["status"])
    banks = BloodBank.objects.filter(is_demo=request.user.is_demo, user__is_demo=request.user.is_demo, user__is_verified=True).order_by("name")
    return render(request, "admin/inventory.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "rows": rows[:500], "banks": banks, "statuses": Status})
