import uuid

from django.conf import settings
from django.db import models

from .choices import BloodGroup, Component, Status


def new_code():
    return "BL-" + uuid.uuid4().hex[:8].upper()


class BloodUnit(models.Model):
    bank = models.ForeignKey("bloodbanks.BloodBank", on_delete=models.PROTECT, related_name="units")
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="donated_units")
    unit_code = models.CharField(max_length=20, unique=True, default=new_code)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    component = models.CharField(max_length=20, choices=Component.choices, default=Component.WHOLE)
    volume_ml = models.PositiveIntegerField(default=350)
    storage_location = models.CharField(max_length=100, blank=True, default="")
    collected_on = models.DateField()
    expiry_date = models.DateField(db_index=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COLLECTED)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "blood_units"
        indexes = [models.Index(fields=["bank", "blood_group", "component", "status"]),
                   models.Index(fields=["status", "expiry_date"])]

    def __str__(self):
        return f"{self.unit_code} {self.blood_group}"


class InventoryMovement(models.Model):
    unit = models.ForeignKey(BloodUnit, on_delete=models.CASCADE, related_name="movements")
    from_bank = models.ForeignKey("bloodbanks.BloodBank", null=True, blank=True, on_delete=models.SET_NULL, related_name="outgoing_movements")
    to_bank = models.ForeignKey("bloodbanks.BloodBank", null=True, blank=True, on_delete=models.SET_NULL, related_name="incoming_movements")
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=Status.choices)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    note = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventory_movements"
        ordering = ["created_at"]


class BloodTest(models.Model):
    class Result(models.TextChoices):
        PASSED = "passed", "Passed"
        FAILED = "failed", "Failed"
        INCONCLUSIVE = "inconclusive", "Inconclusive"

    unit = models.ForeignKey(BloodUnit, on_delete=models.CASCADE, related_name="tests")
    test_type = models.CharField(max_length=50)
    result = models.CharField(max_length=16, choices=Result.choices)
    tested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="blood_tests")
    tested_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_tests"
        indexes = [models.Index(fields=["unit", "test_type", "result"])]


class BloodDisposal(models.Model):
    unit = models.OneToOneField(BloodUnit, on_delete=models.PROTECT, related_name="disposal")
    reason = models.CharField(max_length=255)
    disposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    disposed_at = models.DateTimeField(auto_now_add=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "blood_disposals"
