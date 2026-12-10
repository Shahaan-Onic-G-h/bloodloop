from django.core.exceptions import ValidationError
from django.db import transaction
from .models import SystemSetting

DEFAULTS = {"expiry_alert_window_days": "7", "low_stock_threshold": "5"}


def get_setting(key, is_demo=False):
    row = SystemSetting.objects.filter(key=key, is_demo=is_demo).first()
    return row.value if row else DEFAULTS.get(key, "")


@transaction.atomic
def update_setting(key, value, user):
    if user.role != "admin":
        raise ValidationError("Only administrators may update system settings.")
    if key not in DEFAULTS or not value.isdigit() or not 1 <= int(value) <= 365:
        raise ValidationError("Choose a valid numeric value for this setting.")
    row, _ = SystemSetting.objects.update_or_create(key=key, is_demo=user.is_demo,
        defaults={"value": value, "updated_by": user})
    from apps.audit.services import audit
    audit("setting.updated", user, row, details={"key": key, "value": value})
    return row
