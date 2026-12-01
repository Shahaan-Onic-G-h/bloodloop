from django.conf import settings
from django.db import models


class DonationCamp(models.Model):
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.CASCADE, related_name="camps")
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=80, db_index=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    capacity = models.PositiveSmallIntegerField(default=50)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "donation_camps"
        ordering = ["starts_at"]


class DonationAppointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donation_appointments")
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="appointments")
    camp = models.ForeignKey(DonationCamp, null=True, blank=True, on_delete=models.SET_NULL, related_name="appointments")
    appointment_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    donor_note = models.CharField(max_length=300, blank=True)
    staff_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "donation_appointments"
        indexes = [models.Index(fields=["bank", "status", "appointment_at"])]
