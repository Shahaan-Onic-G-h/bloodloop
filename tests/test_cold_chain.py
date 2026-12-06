from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.cold_chain.models import ColdChainAlert, QuarantineEvent
from apps.cold_chain.services import quarantine_unit, record_simulated_reading, review_quarantine, save_limits
from apps.inventory.choices import Status
from apps.inventory.services import record_test, register_unit, transition


class ColdChainTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="coldbank", email="cold@test.local", password="Str0ng-Passw0rd!",
            role="blood_bank", is_verified=True)
        self.bank = BloodBank.objects.create(user=self.user, name="Cold Chain Bank", city="Kochi")

    def test_configurable_simulated_alert_quarantine_and_human_release(self):
        save_limits(self.bank, self.user, "rbc", Decimal("2"), Decimal("6"))
        reading, alert = record_simulated_reading(self.bank, self.user, "rbc", "8")
        self.assertTrue(reading.is_simulated)
        self.assertIsNotNone(alert)
        unit = register_unit(self.bank, self.user, blood_group="A+", component="rbc",
            collected_on=date.today() - timedelta(days=2), expiry_date=date.today() + timedelta(days=20), storage_location="Cold room shelf")
        transition(unit.pk, self.bank, "testing", self.user)
        record_test(unit.pk, self.bank, self.user, "ABO_RH", "passed")
        record_test(unit.pk, self.bank, self.user, "TTI", "passed")
        transition(unit.pk, self.bank, Status.AVAILABLE, self.user)
        event = quarantine_unit(alert.pk, unit.pk, self.bank, self.user, "Simulated alert review")
        unit.refresh_from_db()
        self.assertEqual(unit.status, Status.QUARANTINED)
        review_quarantine(event.pk, self.bank, self.user, "release", "Authorized after review")
        unit.refresh_from_db(); event.refresh_from_db()
        self.assertEqual(unit.status, Status.AVAILABLE)
        self.assertEqual(event.status, QuarantineEvent.Status.RELEASED)

    def test_missing_component_limits_do_not_create_false_temperature_alert(self):
        _, alert = record_simulated_reading(self.bank, self.user, "platelets", "99")
        self.assertIsNone(alert)

    def test_invalid_temperature_limit_is_rejected(self):
        with self.assertRaises(ValidationError):
            save_limits(self.bank, self.user, "rbc", "6", "2")
