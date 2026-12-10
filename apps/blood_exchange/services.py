from datetime import date
from django.core.exceptions import ValidationError
from django.db import transaction
from apps.inventory.choices import Status
from apps.inventory.models import InventoryMovement
from apps.inventory.models import BloodUnit
from .models import ExchangeOffer, ExchangeOfferItem, ExchangeRequest
from apps.audit.services import audit
from apps.notifications.services import notify


@transaction.atomic
def create_offer(bank, user, unit_ids, note=""):
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff can offer units.")
    units = list(bank.units.select_for_update().filter(pk__in=set(unit_ids)).order_by("pk"))
    if not units or len(units) != len(set(unit_ids)):
        raise ValidationError("Select units owned by this bank.")
    if any(unit.is_demo != bank.is_demo for unit in units):
        raise ValidationError("Simulation and operational stock cannot be mixed in an offer.")
    if any(unit.status != Status.AVAILABLE or unit.expiry_date < date.today() or
           unit.request_match.exclude(status__in=["declined", "rejected", "damaged", "cancelled"]).exists() for unit in units):
        raise ValidationError("Only unreserved, available, unexpired units may be offered.")
    is_demo = any(unit.is_demo for unit in units)
    offer = ExchangeOffer.objects.create(bank=bank, note=note[:255], is_demo=is_demo)
    ExchangeOfferItem.objects.bulk_create([ExchangeOfferItem(offer=offer, unit=unit, is_demo=unit.is_demo) for unit in units])
    audit("exchange.offer_created", user, offer, details={"unit_count": len(units)})
    return offer


@transaction.atomic
def request_exchange(offer_id, bank, user, note=""):
    offer = ExchangeOffer.objects.select_for_update().get(pk=offer_id, status=ExchangeOffer.Status.OPEN)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified banks may request exchange units.")
    if offer.bank_id == bank.pk:
        raise ValidationError("A bank cannot request its own offer.")
    if offer.is_demo != bank.is_demo or offer.bank.is_demo != bank.is_demo or user.is_demo != bank.is_demo:
        raise ValidationError("Simulation and operational exchange offers cannot be mixed.")
    if offer.requests.filter(requester_bank=bank).exists():
        raise ValidationError("Your bank has already requested this offer.")
    req = ExchangeRequest.objects.create(offer=offer, requester_bank=bank, note=note[:255], is_demo=offer.is_demo or bank.is_demo)
    audit("exchange.requested", user, req)
    notify(offer.bank.user, "Blood exchange request", f"{bank.name} requested your offer {offer.pk}.")
    return req


@transaction.atomic
def approve_exchange(exchange_request_id, owner_bank, user):
    req = ExchangeRequest.objects.select_for_update().select_related("offer").get(pk=exchange_request_id, offer__bank=owner_bank)
    if user.role != "blood_bank" or user.bank.pk != owner_bank.pk or not user.is_verified:
        raise ValidationError("Only the offering bank can approve an exchange.")
    if req.status != ExchangeRequest.Status.PENDING or req.offer.status != ExchangeOffer.Status.OPEN:
        raise ValidationError("This exchange is no longer pending.")
    items = list(req.offer.items.select_related("unit").select_for_update().order_by("unit_id"))
    units = list(BloodUnit.objects.select_for_update().filter(
        pk__in=[item.unit_id for item in items], bank=owner_bank).order_by("pk"))
    if not units or len(units) != len(items) or any(u.status != Status.AVAILABLE or u.expiry_date < date.today() for u in units):
        raise ValidationError("One or more offered units are no longer eligible for transfer.")
    for unit in units:
        InventoryMovement.objects.create(unit=unit, from_status=unit.status, to_status=unit.status, performed_by=user,
            from_bank=owner_bank, to_bank=req.requester_bank, note="Approved inter-bank exchange")
        unit.bank = req.requester_bank
        unit.save(update_fields=["bank", "updated_at"])
    req.status = ExchangeRequest.Status.APPROVED
    req.save(update_fields=["status", "updated_at"])
    req.offer.status = ExchangeOffer.Status.CLOSED
    req.offer.save(update_fields=["status", "updated_at"])
    audit("exchange.approved", user, req, details={"from_bank": owner_bank.pk, "to_bank": req.requester_bank_id, "unit_count": len(units)})
    notify(req.requester_bank.user, "Blood exchange approved", f"Your exchange request {req.pk} has been approved.")
    return req


@transaction.atomic
def decline_exchange(exchange_request_id, owner_bank, user):
    req = ExchangeRequest.objects.select_for_update().get(pk=exchange_request_id, offer__bank=owner_bank, status=ExchangeRequest.Status.PENDING)
    if user.role != "blood_bank" or user.bank.pk != owner_bank.pk or not user.is_verified:
        raise ValidationError("Only the offering bank can decline an exchange.")
    req.status = ExchangeRequest.Status.DECLINED
    req.save(update_fields=["status", "updated_at"])
    audit("exchange.declined", user, req)
    notify(req.requester_bank.user, "Blood exchange declined", f"Your exchange request {req.pk} was declined.")
    return req
