from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class ColdChainLimit(models.Model):
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.CASCADE, related_name="cold_chain_limits")
    component = models.CharField(max_length=20)
    minimum_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    maximum_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cold_chain_limits"
        constraints = [models.UniqueConstraint(fields=["bank", "component"], name="unique_bank_component_temp_limit")]

    def clean(self):
        if self.maximum_celsius <= self.minimum_celsius:
            raise ValidationError("Maximum temperature must exceed minimum temperature.")


class TemperatureReading(models.Model):
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.CASCADE, related_name="temperature_readings")
    component = models.CharField(max_length=20)
    temperature_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    observed_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    is_simulated = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "temperature_readings"
        ordering = ["-observed_at"]


class ColdChainAlert(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REVIEWED = "reviewed", "Reviewed"

    reading = models.OneToOneField(TemperatureReading, on_delete=models.PROTECT, related_name="alert")
    minimum_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    maximum_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "cold_chain_alerts"
        ordering = ["-created_at"]


class QuarantineEvent(models.Model):
    class Status(models.TextChoices):
        QUARANTINED = "quarantined", "Quarantined"
        RELEASED = "released", "Released after review"
        DISCARDED = "discarded", "Discarded"

    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.PROTECT, related_name="quarantine_events")
    alert = models.ForeignKey(ColdChainAlert, on_delete=models.PROTECT, related_name="quarantined_units")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUARANTINED)
    reason = models.CharField(max_length=255)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="quarantine_events")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_quarantines")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "quarantine_events"
        ordering = ["-created_at"]
