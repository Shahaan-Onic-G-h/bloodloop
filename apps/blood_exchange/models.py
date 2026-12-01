from django.db import models


class ExchangeOffer(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="exchange_offers")
    note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "exchange_offers"


class ExchangeOfferItem(models.Model):
    offer = models.ForeignKey(ExchangeOffer, on_delete=models.CASCADE, related_name="items")
    unit = models.OneToOneField("inventory.BloodUnit", on_delete=models.PROTECT, related_name="exchange_offer_item")
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "exchange_offer_items"


class ExchangeRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    offer = models.ForeignKey(ExchangeOffer, on_delete=models.PROTECT, related_name="requests")
    requester_bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="exchange_requests")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "exchange_requests"
        constraints = [models.UniqueConstraint(fields=["offer", "requester_bank"], name="unique_exchange_requester")]
