from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_POST
from apps.accounts.views import SIDEBAR
from .models import Notification
from .services import mark_read


@login_required
def inbox(request):
    rows = Notification.objects.filter(recipient=request.user)
    return render(request, "notifications/inbox.html", {"role": request.user.role, "sidebar": SIDEBAR[request.user.role], "rows": rows})


@login_required
@require_POST
def read_all(request):
    mark_read(request.user)
    return inbox(request)
