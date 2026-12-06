from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital


class DashboardRenderingTests(TestCase):
    def create_user(self, name, role):
        return User.objects.create_user(username=name, email=f"{name}@test.local", password="Str0ng-Passw0rd!",
            role=role, is_verified=True)

    def test_donor_dashboard_shows_database_backed_summaries(self):
        donor = self.create_user("donor_dash", "donor")
        self.client.login(username=donor.username, password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("accounts:donor"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recorded donations")
        self.assertContains(response, "Emergency contact requests")

    def test_hospital_dashboard_shows_recent_requests_section(self):
        hospital_user = self.create_user("hospital_dash", "hospital")
        Hospital.objects.create(user=hospital_user, name="Dash Hospital", city="Kochi")
        self.client.login(username=hospital_user.username, password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("accounts:hospital"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recent requests")

    def test_blood_bank_dashboard_shows_inventory_and_quarantine_stats(self):
        bank_user = self.create_user("bank_dash", "blood_bank")
        BloodBank.objects.create(user=bank_user, name="Dash Bank", city="Kochi")
        self.client.login(username=bank_user.username, password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("accounts:blood_bank"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Quarantined units")
        self.assertContains(response, "Recent inventory activity")

    def test_admin_dashboard_renders_live_summary_and_audit_activity(self):
        admin = self.create_user("admin_dash", "admin")
        self.client.login(username=admin.username, password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("accounts:admin"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recent audit activity")
