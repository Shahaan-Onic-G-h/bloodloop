from django.test import TestCase
from rest_framework.test import APIClient
from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.hospitals.models import Hospital


class PermissionMatrixTests(TestCase):
    def setUp(self):
        self.users = {}
        for role in ("donor", "hospital", "blood_bank", "admin"):
            user = User.objects.create_user(username=f"matrix_{role}", email=f"matrix_{role}@test.local",
                password="Test-Only-Password-55!", role=role, is_verified=True)
            self.users[role] = user
        Hospital.objects.create(user=self.users["hospital"], name="Matrix Hospital")
        BloodBank.objects.create(user=self.users["blood_bank"], name="Matrix Blood Bank")

    def test_protected_page_matrix(self):
        pages = {
            "/dashboard/donor/": {"donor"},
            "/dashboard/donor/profile/": {"donor"},
            "/dashboard/donor/eligibility/": {"donor"},
            "/dashboard/donor/history/": {"donor"},
            "/dashboard/donor/passport/": {"donor"},
            "/dashboard/donor/rare-registry/": {"donor"},
            "/dashboard/donor/appointments/": {"donor"},
            "/dashboard/hospital/": {"hospital"},
            "/dashboard/hospital/requests/new/": {"hospital"},
            "/dashboard/hospital/requests/": {"hospital"},
            "/dashboard/hospital/radar/": {"hospital"},
            "/dashboard/hospital/dispatch/": {"hospital"},
            "/dashboard/bank/": {"blood_bank"},
            "/dashboard/bank/profile/": {"blood_bank"},
            "/dashboard/bank/inventory/": {"blood_bank"},
            "/dashboard/bank/donations/new/": {"blood_bank"},
            "/dashboard/bank/testing/": {"blood_bank"},
            "/dashboard/bank/requests/": {"blood_bank"},
            "/dashboard/bank/appointments/": {"blood_bank"},
            "/dashboard/bank/expiry-rescue/": {"blood_bank"},
            "/dashboard/bank/exchange/": {"blood_bank"},
            "/dashboard/bank/dispatch/": {"blood_bank"},
            "/dashboard/admin/": {"admin"},
            "/dashboard/admin/verify/": {"admin"},
            "/dashboard/admin/users/": {"admin"},
            "/dashboard/admin/inventory/": {"admin"},
            "/dashboard/admin/exchanges/": {"admin"},
            "/dashboard/admin/disaster/": {"admin", "blood_bank"},
            "/dashboard/admin/regional-map/": {"admin"},
            "/dashboard/admin/forecast/": {"admin"},
            "/dashboard/admin/audit/": {"admin"},
            "/dashboard/admin/settings/": {"admin"},
            "/dashboard/staff/rare-donors/": {"admin", "blood_bank"},
            "/dashboard/analytics/": {"donor", "hospital", "blood_bank", "admin"},
            "/dashboard/reports/": {"hospital", "blood_bank", "admin"},
            "/dashboard/notifications/": {"donor", "hospital", "blood_bank", "admin"},
            "/dashboard/reports/stock/csv/": {"hospital", "blood_bank", "admin"},
        }
        for path, allowed in pages.items():
            self.client.logout()
            guest_response = self.client.get(path)
            self.assertEqual(guest_response.status_code, 302, f"anonymous access to {path}")
            for role, user in self.users.items():
                self.client.force_login(user)
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200 if role in allowed else 403,
                                 f"{role} access to {path}: {response.status_code}")

    def test_api_requires_login_and_scopes_notifications(self):
        self.assertEqual(self.client.get("/api/stock/").status_code, 403)
        self.client.force_login(self.users["donor"])
        for path in ("/api/stock/", "/api/units/", "/api/requests/", "/api/notifications/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            self.assertIn("results", response.json(), path)
