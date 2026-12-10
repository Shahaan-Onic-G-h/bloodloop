from datetime import date

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from .choices import BloodGroup, Component, Status
from .forms import BankProfileForm, UnitForm
from .models import BloodTest, BloodUnit
from .services import REQUIRED_TESTS, correct_unit, next_statuses, record_test, register_unit, transition


def _shell(request, **extra):
    return {"role": request.user.role, "sidebar": SIDEBAR[request.user.role], **extra}


def _bank(request):
    bank, _ = BloodBank.objects.get_or_create(user=request.user, defaults={"name": request.user.first_name or request.user.username})
    return bank


def _verified_bank(request):
    if not request.user.is_verified:
        raise PermissionDenied("Your blood bank has not been verified yet.")
    return _bank(request)


@role_required("blood_bank")
def inventory_list(request):
    bank = _bank(request)
    units = bank.units.all()
    for key in ("blood_group", "component", "status"):
        if request.GET.get(key):
            units = units.filter(**{key: request.GET[key]})
    stock = {r["blood_group"]: r["n"] for r in bank.units.filter(is_demo=False, status=Status.AVAILABLE, expiry_date__gte=date.today())
             .values("blood_group").annotate(n=Count("id"))}
    demo_stock = {r["blood_group"]: r["n"] for r in bank.units.filter(is_demo=True, status=Status.AVAILABLE, expiry_date__gte=date.today())
                  .values("blood_group").annotate(n=Count("id"))}
    rows = [(u, next_statuses(u)) for u in units.order_by("expiry_date")[:200]]
    return render(request, "inventory/list.html", _shell(request, bank=bank, rows=rows, today=date.today(),
                  stock=[(g.value, stock.get(g.value, 0)) for g in BloodGroup],
                  demo_stock=[(g.value, demo_stock.get(g.value, 0)) for g in BloodGroup if demo_stock.get(g.value, 0)],
                  groups=BloodGroup, components=Component, statuses=Status))


@role_required("blood_bank")
def add_unit(request):
    bank = _verified_bank(request)
    form = UnitForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = {k: v for k, v in form.cleaned_data.items() if k != "donor_email"}
        unit = register_unit(bank, request.user, donor=form.donor, **data)
        messages.success(request, f"Unit {unit.unit_code} registered. Next step: send it to testing.")
        return redirect("inventory:list")
    return render(request, "inventory/form.html", _shell(request, form=form, title="Register a donation"))


@role_required("blood_bank")
def edit_unit(request, pk):
    bank = _verified_bank(request)
    unit = BloodUnit.objects.filter(pk=pk, bank=bank).first()
    if unit is None:
        raise PermissionDenied
    form = UnitForm(request.POST or None, instance=unit)
    form.fields["donor_email"].required = False
    if unit.donor_id:
        form.fields["donor_email"].initial = unit.donor.email
    if request.method == "POST" and form.is_valid():
        try:
            data = {k: v for k, v in form.cleaned_data.items() if k not in ("donor_email", "donor")}
            data["donor"] = form.donor
            correct_unit(unit.pk, bank, request.user, correction_reason=request.POST.get("correction_reason", ""), **data)
            messages.success(request, f"Unit {unit.unit_code} corrected and audited.")
            return redirect("inventory:list")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    return render(request, "inventory/form.html", _shell(request, form=form, title=f"Correct unit {unit.unit_code}", correction=True))


@role_required("blood_bank")
@require_POST
def unit_transition(request, pk):
    bank = _verified_bank(request)
    try:
        unit = transition(pk, bank, request.POST.get("to", ""), request.user, request.POST.get("note", ""))
        messages.success(request, f"{unit.unit_code} is now {unit.get_status_display().lower()}.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    except BloodUnit.DoesNotExist:
        raise PermissionDenied
    return redirect("inventory:list")


@role_required("blood_bank")
@require_POST
def add_test(request, pk):
    bank = _verified_bank(request)
    try:
        record_test(pk, bank, request.user, request.POST.get("test_type", ""), request.POST.get("result", ""), request.POST.get("notes", "")[:255])
        messages.success(request, "Test result recorded in the unit journey.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    except BloodUnit.DoesNotExist:
        raise PermissionDenied
    return redirect("inventory:testing")


@role_required("blood_bank")
def testing_list(request):
    bank = _verified_bank(request)
    units = bank.units.filter(status=Status.TESTING).prefetch_related("tests").order_by("expiry_date")
    return render(request, "inventory/testing.html", _shell(request, units=units, required_tests=REQUIRED_TESTS,
        test_types=BloodTest._meta.get_field("test_type"), results=BloodTest.Result))


@role_required("blood_bank")
def bank_profile(request):
    form = BankProfileForm(request.POST or None, instance=_bank(request))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("inventory:profile")
    return render(request, "inventory/form.html", _shell(request, form=form, title="Blood bank profile"))


def find_blood(request):
    """Public search. Counts only: available, unexpired units. Indicative, not a reservation or clinical match."""
    demo = bool(request.user.is_authenticated and request.user.is_demo)
    group, comp, city = request.GET.get("group", ""), request.GET.get("component", ""), request.GET.get("city", "").strip()
    results = None
    if group in BloodGroup.values:
        qs = BloodUnit.objects.filter(is_demo=demo, bank__is_demo=demo, bank__user__is_demo=demo, status=Status.AVAILABLE, expiry_date__gte=date.today(), blood_group=group, bank__user__is_verified=True)
        if comp in Component.values:
            qs = qs.filter(component=comp)
        if city:
            qs = qs.filter(bank__city__icontains=city)
        results = qs.values("bank__name", "bank__city", "bank__phone").annotate(n=Count("id")).order_by("-n")
    return render(request, "inventory/find_blood.html", {"groups": BloodGroup, "components": Component, "results": results,
                  "q": {"group": group, "component": comp, "city": city}})
