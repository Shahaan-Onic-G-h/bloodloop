from django.conf import settings
from django.db import models


class SystemSetting(models.Model):
    key = models.SlugField(max_length=60)
    value = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=False)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "system_settings"
        constraints = [models.UniqueConstraint(fields=["key", "is_demo"], name="unique_setting_demo_scope")]


class ExpiryAlert(models.Model):
    unit = models.ForeignKey("inventory.BloodUnit", on_delete=models.CASCADE, related_name="expiry_alerts")
    alert_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_demo = models.BooleanField(default=False)

    class Meta:
        db_table = "expiry_alerts"
        constraints = [models.UniqueConstraint(fields=["unit", "alert_date"], name="unique_unit_expiry_alert_day")]
