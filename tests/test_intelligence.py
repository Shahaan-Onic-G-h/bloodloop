from datetime import date, datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import TestCase, override_settings
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db import models

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import audit, verify_chain
from apps.blood_requests.models import BloodRequest, RequestMatch
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital
from apps.compatibility.rules import compatible
from apps.inventory.choices import Component
from apps.inventory.models import BloodUnit
from apps.intelligence.services import expiry_risk
from apps.forecasting.models import DemandPrediction
from apps.forecasting.services import retrain_forecasts
from apps.intelligence.services import donation_camp_recommendations, redistribution_recommendations


class IntelligenceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="bank", email="bank@test.local", password="Str0ng-Passw0rd!",
            role="blood_bank", is_verified=True)
        self.bank = BloodBank.objects.create(user=self.user, name="Demo bank", city="Kochi")

    def test_red_cell_compatibility_uses_abo_rhd_planning_matrix(self):
        self.assertTrue(compatible("O-", "AB+", Component.RBC))
        self.assertTrue(compatible("A-", "A+", Component.RBC))
        self.assertFalse(compatible("A+", "A-", Component.RBC))
        self.assertFalse(compatible("B+", "A+", Component.RBC))

    def test_plasma_uses_conservative_reverse_abo_rule(self):
        self.assertTrue(compatible("AB+", "O-", Component.PLASMA))
        self.assertFalse(compatible("O-", "A+", Component.PLASMA))

    def test_non_rbc_cellular_components_match_exact_group_only(self):
        self.assertTrue(compatible("A+", "A+", Component.PLATELETS))
        self.assertFalse(compatible("O-", "AB+", Component.PLATELETS))

    def test_expiry_risk_is_fefo_ranked_and_bounded(self):
        today = date.today()
        first = BloodUnit.objects.create(bank=self.bank, blood_group="O+", component="rbc",
            collected_on=today - timedelta(days=1), expiry_date=today + timedelta(days=2), status="available")
        BloodUnit.objects.create(bank=self.bank, blood_group="O+", component="rbc",
            collected_on=today - timedelta(days=1), expiry_date=today + timedelta(days=12), status="available")
        rows = expiry_risk(self.bank.units.all(), today=today)
        self.assertEqual(rows[0]["unit"].pk, first.pk)
        self.assertEqual(rows[0]["fefo_position"], 1)
        self.assertTrue(all(0 <= row["risk"] <= 100 for row in rows))

    def test_audit_log_chain_verifies_and_rejects_model_mutation(self):
        row = audit("test.action", self.user, self.bank)
        self.assertEqual(row.previous_hash, "0" * 64)
        self.assertTrue(verify_chain()["valid"])
        row.action = "tampered"
        with self.assertRaises(ValidationError):
            row.save()
        models.QuerySet.update(AuditLog._base_manager.filter(pk=row.pk), action="tampered")
        self.assertFalse(verify_chain()["valid"])

    def test_forecast_reports_holdout_accuracy_against_baseline(self):
        from apps.inventory.choices import Component
        from apps.inventory.models import BloodUnit
        unit = BloodUnit.objects.create(bank=self.bank, blood_group="O+", component=Component.RBC,
            collected_on=date.today() - timedelta(days=1), expiry_date=date.today() + timedelta(days=20), status="available")
        hospital_user = User.objects.create_user(username="forecast_hospital", email="forecast-hospital@test.local",
            password="Str0ng-Passw0rd!", role="hospital", is_verified=True)
        hospital = Hospital.objects.create(user=hospital_user, name="Forecast Hospital", city="Kochi")
        monday = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        for week in range(12):
            created = timezone.make_aware(datetime.combine(monday - timedelta(weeks=12-week), time.min))
            request = BloodRequest.objects.create(hospital=hospital, blood_group="O+", component=Component.RBC,
                units_requested=1, needed_by=timezone.now() + timedelta(days=2), created_at=created, status="fulfilled")
            RequestMatch.objects.create(request=request, unit=unit, bank=self.bank, status="received")
        with TemporaryDirectory() as tmp, override_settings(BASE_DIR=Path(tmp)):
            result = retrain_forecasts()
        segment = result[f"{self.bank.pk}:O+:{Component.RBC}"]
        self.assertTrue(segment["sufficient"])
        self.assertIsNotNone(segment["model_mae"])
        self.assertIsNotNone(segment["baseline_mae"])
        self.assertEqual(DemandPrediction.objects.filter(bank=self.bank, blood_group="O+", component=Component.RBC).count(), 4)

    def test_redistribution_calculates_compatible_distance_time_and_cost(self):
        from apps.inventory.models import BloodUnit
        from apps.forecasting.models import DemandPrediction
        from apps.inventory.choices import Component
        receiver_user = User.objects.create_user(username="receiver", email="receiver@test.local", password="Str0ng-Passw0rd!", role="blood_bank", is_verified=True)
        receiver = BloodBank.objects.create(user=receiver_user, name="Receiver", city="Thrissur", latitude=10.5276, longitude=76.2144)
        self.bank.latitude, self.bank.longitude = 9.9312, 76.2673
        self.bank.save()
        today = timezone.localdate()
        start = today - timedelta(days=today.weekday()) + timedelta(weeks=1)
        for offset in range(4):
            for bank, group, demand in ((self.bank, "O-", 0.5), (receiver, "A+", 4.0)):
                DemandPrediction.objects.create(bank=bank, blood_group=group, component=Component.RBC,
                    week_start=start + timedelta(weeks=offset), predicted_units=demand, insufficient_data=False)
        for index in range(6):
            BloodUnit.objects.create(bank=self.bank, blood_group="O-", component=Component.RBC,
                collected_on=today-timedelta(days=2), expiry_date=today+timedelta(days=20+index), status="available")
        proposals = redistribution_recommendations()
        proposal = next(row for row in proposals if row["from_bank"] == self.bank and row["to_bank"] == receiver
            and row["donor_group"] == "O-" and row["recipient_group"] == "A+")
        self.assertGreater(proposal["distance_km"], 0)
        self.assertEqual(proposal["travel_minutes"], round(proposal["distance_km"] / 40 * 60))
        self.assertEqual(proposal["transport_cost"], round(proposal["distance_km"] * 15, 2))

    def test_camp_recommendations_only_use_evidenced_deficits(self):
        from apps.inventory.choices import Component
        start = timezone.localdate() - timedelta(days=timezone.localdate().weekday()) + timedelta(weeks=1)
        for offset in range(4):
            DemandPrediction.objects.create(bank=self.bank, blood_group="A+", component=Component.RBC,
                week_start=start + timedelta(weeks=offset), predicted_units=3, insufficient_data=False)
        rows = donation_camp_recommendations()
        self.assertTrue(any(row["city"] == self.bank.city and row["group"] == "A+" and row["deficit"] > 0 for row in rows))
