from django.conf import settings
from django.db import models


class EmergencyDonorOffer(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting donor consent"
        ACCEPTED = "accepted", "Donor accepted contact request"
        DECLINED = "declined", "Donor declined contact request"

    request = models.ForeignKey("blood_requests.BloodRequest", on_delete=models.CASCADE, related_name="donor_offers")
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="emergency_offers")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_emergency_offers")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "emergency_donor_offers"
        constraints = [models.UniqueConstraint(fields=["request", "donor"], name="unique_emergency_donor_offer")]
        ordering = ["-created_at"]
