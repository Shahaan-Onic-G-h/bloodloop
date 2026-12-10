import csv
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.dateparse import parse_date
from apps.accounts.views import SIDEBAR
from .models import AuditLog
from .services import verify_chain


def _logs(request):
    rows = AuditLog.objects.filter(is_demo=request.user.is_demo).select_related("user")
    if request.GET.get("user", "").isdigit():
        rows = rows.filter(user_id=int(request.GET["user"]))
    if request.GET.get("action"):
        rows = rows.filter(action__icontains=request.GET["action"][:100])
    start, end = parse_date(request.GET.get("from", "")), parse_date(request.GET.get("to", ""))
    if start: rows = rows.filter(created_at__date__gte=start)
    if end: rows = rows.filter(created_at__date__lte=end)
    return rows.order_by("-created_at")


@login_required
def audit_view(request):
    if request.user.role != "admin":
        raise PermissionDenied
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="bloodloop-audit.csv"'
        writer = csv.writer(response); writer.writerow(["timestamp", "user", "action", "object", "object_id", "ip", "details", "previous_hash", "entry_hash"])
        for row in _logs(request).iterator():
            writer.writerow([row.created_at.isoformat(), row.user.get_username() if row.user else "", row.action, row.object_type, row.object_id, row.ip_address or "", row.details, row.previous_hash, row.entry_hash])
        return response
    return render(request, "audit/list.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "rows": _logs(request)[:500], "filters": request.GET, "chain_check": verify_chain()})
