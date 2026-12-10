from django.conf import settings
from django.db import models
from django.utils import timezone


class BloodRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        APPROVED = "approved", "Approved"
        PARTIAL = "partial", "Partially fulfilled"
        FULFILLED = "fulfilled", "Fulfilled"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"

    hospital = models.ForeignKey("hospitals.Hospital", on_delete=models.PROTECT, related_name="requests")
    blood_group = models.CharField(max_length=3)
    component = models.CharField(max_length=20)
    units_requested = models.PositiveSmallIntegerField()
    patient_reference = models.CharField(max_length=32, blank=True, help_text="Use a non-identifying hospital case reference. Do not enter patient names or personal details.")
    needed_by = models.DateTimeField()
    urgency = models.CharField(max_length=12, default="routine")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    notes = models.CharField(max_length=500, blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "blood_requests"
        indexes = [models.Index(fields=["hospital", "status", "created_at"])]


class RequestMatch(models.Model):
    class Status(models.TextChoices):
        RESERVED = "reserved", "Reserved"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"
        DISPATCHED = "dispatched", "Dispatched"
        RECEIVED = "received", "Received"
        DAMAGED = "damaged", "Damaged"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    request = models.ForeignKey(BloodRequest, on_delete=models.CASCADE, related_name="matches")
    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.PROTECT, related_name="request_match")
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="matches")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RESERVED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "request_matches"
