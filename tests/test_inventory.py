from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.inventory.models import BloodUnit
from apps.inventory.services import correct_unit, record_test, register_unit, transition

PW = "Str0ng-Passw0rd!"


def bank(n, verified=True):
    u = User.objects.create_user(username=n, email=f"{n}@x.org", password=PW, role="blood_bank", is_verified=verified, first_name=n)
    return u, BloodBank.objects.create(user=u, name=n, city="Kochi")


def unit(b, u, days=10, **kw):
    expiry = date.today() + timedelta(days=days)
    collected = min(date.today(), expiry - timedelta(days=1))
    kw.setdefault("storage_location", "Test refrigerator shelf")
    return register_unit(b, u, blood_group=kw.pop("g", "O-"), collected_on=collected, expiry_date=expiry, **kw)


class InventoryTests(TestCase):
    def test_unit_record_correction_is_audited_before_testing(self):
        u, b = bank("b1"); x = unit(b, u)
        corrected = correct_unit(x.pk, b, u, correction_reason="Storage shelf entered incorrectly",
            blood_group=x.blood_group, component=x.component, volume_ml=x.volume_ml,
            collected_on=x.collected_on, expiry_date=x.expiry_date, storage_location="Cold room A / shelf 2", donor=x.donor)
        self.assertEqual(corrected.storage_location, "Cold room A / shelf 2")
        self.assertTrue(corrected.movements.filter(note__startswith="Record corrected:").exists())

    def test_unit_record_correction_is_locked_after_safety_testing(self):
        u, b = bank("b1"); x = unit(b, u)
        transition(x.pk, b, "testing", u)
        record_test(x.pk, b, u, "ABO_RH", "passed")
        with self.assertRaises(ValidationError):
            correct_unit(x.pk, b, u, correction_reason="Attempted correction", blood_group="A+",
                component=x.component, volume_ml=x.volume_ml, collected_on=x.collected_on,
                expiry_date=x.expiry_date, storage_location="Room 1", donor=x.donor)

    def test_lifecycle_and_audit_trail(self):
        u, b = bank("b1"); x = unit(b, u)
        transition(x.pk, b, "testing", u)
        record_test(x.pk, b, u, "ABO_RH", "passed"); record_test(x.pk, b, u, "TTI", "passed")
        transition(x.pk, b, "available", u)
        self.assertEqual(x.movements.count(), 5)

    def test_cannot_skip_testing(self):
        u, b = bank("b1"); x = unit(b, u)
        with self.assertRaises(ValidationError):
            transition(x.pk, b, "available", u)

    def test_expired_unit_cannot_be_released(self):
        u, b = bank("b1"); x = unit(b, u, days=-1)
        transition(x.pk, b, "testing", u)
        with self.assertRaises(ValidationError):
            transition(x.pk, b, "available", u)

    def test_unit_requires_all_passed_safety_tests(self):
        u, b = bank("b1"); x = unit(b, u)
        transition(x.pk, b, "testing", u)
        record_test(x.pk, b, u, "ABO_RH", "passed")
        with self.assertRaises(ValidationError):
            transition(x.pk, b, "available", u)

    def test_other_bank_cannot_touch_unit(self):
        u, b = bank("b1"); u2, b2 = bank("b2"); x = unit(b, u)
        with self.assertRaises(BloodUnit.DoesNotExist):
            transition(x.pk, b2, "testing", u2)

    def test_search_shows_only_available_unexpired_verified(self):
        u, b = bank("b1"); u2, b2 = bank("b2", verified=True)
        ok = unit(b, u); transition(ok.pk, b, "testing", u)
        record_test(ok.pk, b, u, "ABO_RH", "passed"); record_test(ok.pk, b, u, "TTI", "passed")
        transition(ok.pk, b, "available", u)
        unit(b, u)  # still 'collected'
        hidden = unit(b2, u2); BloodUnit.objects.filter(pk=hidden.pk).update(status="available")
        u2.is_verified = False; u2.save(update_fields=["is_verified", "updated_at"])
        r = self.client.get(reverse("inventory:find"), {"group": "O-"})
        self.assertContains(r, "b1"); self.assertNotContains(r, "b2"); self.assertContains(r, ">1<")

    def test_unverified_bank_cannot_register_donation(self):
        u, b = bank("b1", verified=False)
        self.client.login(username="b1", password=PW)
        self.assertEqual(self.client.get(reverse("inventory:add")).status_code, 403)
