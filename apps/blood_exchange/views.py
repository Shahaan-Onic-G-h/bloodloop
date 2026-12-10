from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.accounts.permissions import role_required
from apps.accounts.views import SIDEBAR
from apps.bloodbanks.models import BloodBank
from apps.inventory.choices import Status
from .models import ExchangeOffer, ExchangeRequest
from .services import approve_exchange, create_offer, decline_exchange, request_exchange


@role_required("blood_bank")
def exchange_home(request):
    bank = get_object_or_404(BloodBank, user=request.user)
    offers = ExchangeOffer.objects.filter(is_demo=bank.is_demo, status=ExchangeOffer.Status.OPEN).exclude(bank=bank).select_related("bank").prefetch_related("items__unit")
    own_offers = ExchangeOffer.objects.filter(bank=bank).prefetch_related("items__unit", "requests__requester_bank")
    available = bank.units.filter(is_demo=bank.is_demo, status=Status.AVAILABLE)
    return render(request, "exchange/home.html", {"role": "blood_bank", "sidebar": SIDEBAR["blood_bank"], "offers": offers, "own_offers": own_offers, "available": available})


@role_required("blood_bank")
@require_POST
def offer(request):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        create_offer(bank, request.user, request.POST.getlist("units"), request.POST.get("note", ""))
        messages.success(request, "Surplus units offered to the verified bank network.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("blood_exchange:home")


@role_required("blood_bank")
@require_POST
def ask(request, offer_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        request_exchange(offer_id, bank, request.user, request.POST.get("note", ""))
        messages.success(request, "Exchange request sent to the offering bank for approval.")
    except (ValidationError, ExchangeOffer.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Offer is no longer open.")
    return redirect("blood_exchange:home")


@role_required("blood_bank")
@require_POST
def decide(request, exchange_id):
    bank = get_object_or_404(BloodBank, user=request.user, user__is_verified=True)
    try:
        fn = approve_exchange if request.POST.get("action") == "approve" else decline_exchange
        fn(exchange_id, bank, request.user)
        messages.success(request, "Exchange decision recorded.")
    except (ValidationError, ExchangeRequest.DoesNotExist) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else "Exchange request is no longer pending.")
    return redirect("blood_exchange:home")


@role_required("admin")
def admin_exchanges(request):
    rows = ExchangeRequest.objects.filter(is_demo=request.user.is_demo).select_related("offer__bank", "requester_bank").prefetch_related("offer__items__unit").order_by("-created_at")
    return render(request, "exchange/admin.html", {"role": "admin", "sidebar": SIDEBAR["admin"], "rows": rows})
