from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.shortcuts import redirect, render

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from .models import DonorProfile


class DonorProfileForm(forms.ModelForm):
    class Meta:
        model = DonorProfile
        fields = ("blood_group", "date_of_birth", "city", "available_to_contact", "emergency_opt_in", "rare_registry_opt_in")
        widgets = {"date_of_birth": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for n, f in self.fields.items():
            f.widget.attrs["class"] = "form-check-input" if isinstance(f.widget, forms.CheckboxInput) else ("form-select" if n == "blood_group" else "form-control")


@role_required("donor")
def profile(request):
    from .services import get_or_create_profile
    obj = get_or_create_profile(request.user)
    form = DonorProfileForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        from .services import update_profile
        update_profile(request.user, form.cleaned_data)
        messages.success(request, "Profile saved.")
        return redirect("donors:profile")
    return render(request, "inventory/form.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "form": form, "title": "My donor profile"})


@role_required("donor")
def passport(request):
    from apps.inventory.models import BloodUnit
    donations = BloodUnit.objects.filter(donor=request.user).select_related("bank").order_by("-collected_on")
    return render(request, "donors/passport.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "donations": donations, "count": donations.count()})


@role_required("donor")
def donation_history(request):
    from apps.inventory.models import BloodUnit
    donations = BloodUnit.objects.filter(donor=request.user).select_related("bank").order_by("-collected_on")
    return render(request, "donors/history.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "donations": donations})


@role_required("donor")
def rare_registry(request):
    from .services import get_or_create_rare_registry, update_rare_preferences
    profile, record = get_or_create_rare_registry(request.user)
    if request.method == "POST":
        try:
            record = update_rare_preferences(request.user, request.POST.get("opted_in") == "on", request.POST.get("phenotype", ""))
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("donors:rare")
        messages.success(request, "Rare blood registry preferences saved. Verification is pending staff review.")
    return render(request, "donors/rare.html", {"role": "donor", "sidebar": SIDEBAR["donor"], "record": record, "profile": profile})


@role_required("blood_bank", "admin")
def rare_search(request):
    from .models import RareDonorRegistry
    if request.user.role == "blood_bank" and not request.user.is_verified: raise PermissionDenied
    rows = RareDonorRegistry.objects.filter(is_demo=request.user.is_demo, donor__is_demo=request.user.is_demo,
        opted_in=True, verified_at__isnull=False, donor__is_active=True).select_related("donor").order_by("blood_group")
    if request.GET.get("group"):
        rows = rows.filter(blood_group=request.GET["group"])
    if request.GET.get("q"):
        rows = rows.filter(phenotype__icontains=request.GET["q"][:120])
    return render(request, "donors/rare_search.html", {"role": request.user.role, "sidebar": SIDEBAR[request.user.role], "rows": rows})


@role_required("admin")
@require_POST
def verify_rare(request, registry_id):
    from .models import RareDonorRegistry
    from .services import verify_rare_donor
    try:
        verify_rare_donor(registry_id, request.user, request.POST.get("action") == "approve")
    except (ValidationError, RareDonorRegistry.DoesNotExist) as exc:
        raise PermissionDenied from exc
    return redirect("donors:rare_search")
