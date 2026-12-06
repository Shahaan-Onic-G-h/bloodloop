from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.hospitals.models import Hospital


class HospitalProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="hospital_profile", email="hprofile@test.local",
            password="Str0ng-Passw0rd!", role="hospital", is_verified=False)
        self.hospital = Hospital.objects.create(user=self.user, name="Hospital", city="Kochi")
        self.client.login(username=self.user.username, password="Str0ng-Passw0rd!")

    def test_hospital_can_update_own_profile_with_valid_coordinates(self):
        response = self.client.post(reverse("hospitals:profile"), {"name": "Updated Hospital", "city": "Thrissur",
            "address": "Demo Road", "phone": "1234567890", "latitude": "10.5276", "longitude": "76.2144"})
        self.assertEqual(response.status_code, 302)
        self.hospital.refresh_from_db()
        self.assertEqual(self.hospital.name, "Updated Hospital")
        self.assertEqual(self.hospital.latitude, Decimal("10.527600"))
        self.assertTrue(self.hospital.user.audit_events.filter(action="hospital.profile_updated").exists())

    def test_coordinates_must_be_a_valid_pair_and_in_range(self):
        response = self.client.post(reverse("hospitals:profile"), {"name": "Hospital", "city": "Kochi",
            "latitude": "10", "longitude": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter both coordinates or leave both blank.")
        response = self.client.post(reverse("hospitals:profile"), {"name": "Hospital", "city": "Kochi",
            "latitude": "91", "longitude": "76"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Latitude must be between -90 and 90 degrees.")

    def test_donor_cannot_open_hospital_profile_form(self):
        self.client.logout()
        donor = User.objects.create_user(username="not_hospital", email="not-hospital@test.local",
            password="Str0ng-Passw0rd!", role="donor")
        self.client.login(username=donor.username, password="Str0ng-Passw0rd!")
        self.assertEqual(self.client.get(reverse("hospitals:profile")).status_code, 403)
