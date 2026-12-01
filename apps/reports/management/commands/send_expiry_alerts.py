from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.inventory.choices import Status
from apps.inventory.models import BloodUnit
from apps.audit.services import audit
from apps.notifications.services import notify
from apps.reports.models import ExpiryAlert
from apps.reports.services import get_setting


class Command(BaseCommand):
    help = "Notify verified banks about available units approaching expiry."

    def handle(self, *args, **options):
        today = timezone.localdate()
        window = int(get_setting("expiry_alert_window_days") or 7)
        units = BloodUnit.objects.filter(bank__user__is_verified=True, status=Status.AVAILABLE,
            expiry_date__gte=today, expiry_date__lte=today + timedelta(days=window)).select_related("bank__user")
        sent = 0
        for unit in units:
            with transaction.atomic():
                _, created = ExpiryAlert.objects.get_or_create(unit=unit, alert_date=today)
                if not created: continue
                notify(unit.bank.user, "Blood unit approaching expiry", f"Unit {unit.unit_code} expires on {unit.expiry_date}.", "/dashboard/bank/inventory/")
                audit("unit.expiry_alerted", obj=unit, details={"expires": unit.expiry_date.isoformat()})
                sent += 1
        self.stdout.write(f"Expiry alerts sent: {sent}")
