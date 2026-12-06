from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from .forms import HospitalProfileForm
from .models import Hospital
from .services import update_hospital_profile


@role_required("hospital")
def profile(request):
    hospital = get_object_or_404(Hospital, user=request.user)
    form = HospitalProfileForm(request.POST or None, instance=hospital)
    if request.method == "POST" and form.is_valid():
        update_hospital_profile(hospital, request.user, **form.cleaned_data)
        messages.success(request, "Hospital profile saved and audited.")
        return redirect("hospitals:profile")
    return render(request, "inventory/form.html", {"role": "hospital", "sidebar": SIDEBAR["hospital"],
        "form": form, "title": "Hospital profile"})
