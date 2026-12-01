from django.conf import settings
from django.db import models


class BloodDispatch(models.Model):
    request = models.ForeignKey("blood_requests.BloodRequest", on_delete=models.PROTECT, related_name="dispatches")
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="dispatches")
    hospital = models.ForeignKey("hospitals.Hospital", on_delete=models.PROTECT, related_name="dispatches")
    vehicle = models.CharField(max_length=100, blank=True)
    courier = models.CharField(max_length=120, blank=True)
    tracking_reference = models.CharField(max_length=100, blank=True)
    estimated_arrival = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(auto_now_add=True)
    dispatched_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_dispatches"


class BloodDispatchItem(models.Model):
    dispatch = models.ForeignKey(BloodDispatch, on_delete=models.CASCADE, related_name="items")
    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.PROTECT, related_name="dispatch_items")
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_dispatch_items"
        constraints = [models.UniqueConstraint(fields=["dispatch", "unit"], name="unique_dispatch_unit")]


class BloodReceipt(models.Model):
    dispatch = models.OneToOneField(BloodDispatch, on_delete=models.PROTECT, related_name="receipt")
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    received_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=500, blank=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_receipts"


class BloodReceiptItem(models.Model):
    class Outcome(models.TextChoices):
        RECEIVED = "received", "Received"
        DAMAGED = "damaged", "Damaged"
        REJECTED = "rejected", "Rejected"

    receipt = models.ForeignKey(BloodReceipt, on_delete=models.CASCADE, related_name="items")
    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.PROTECT, related_name="receipt_items")
    outcome = models.CharField(max_length=12, choices=Outcome.choices)
    note = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_receipt_items"
        constraints = [models.UniqueConstraint(fields=["receipt", "unit"], name="unique_receipt_unit")]


class JourneyEvent(models.Model):
    """Supplemental immutable events for milestones without an inventory status change."""
    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.CASCADE, related_name="journey_events")
    event = models.CharField(max_length=30)
    description = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "journey_events"
        ordering = ["created_at"]
