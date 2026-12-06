from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.blood_requests.models import BloodRequest
from apps.bloodbanks.models import BloodBank
from apps.donors.models import DonorProfile
from apps.hospitals.models import Hospital
from apps.inventory.models import BloodUnit
from apps.smart_matching.models import EmergencyDonorOffer
from apps.smart_matching.services import match_inventory, request_donor_contact


class SmartMatchingTests(TestCase):
    def setUp(self):
        self.hospital_user = User.objects.create_user(username="hospital", email="hospital@test.local", password="Str0ng-Passw0rd!", role="hospital", is_verified=True)
        self.hospital = Hospital.objects.create(user=self.hospital_user, name="Hospital", city="Kochi")
        self.bank_user = User.objects.create_user(username="bank", email="bank@test.local", password="Str0ng-Passw0rd!", role="blood_bank", is_verified=True)
        self.bank = BloodBank.objects.create(user=self.bank_user, name="Blood Bank", city="Kochi")
        self.donor = User.objects.create_user(username="donor", email="donor-private@test.local", password="Str0ng-Passw0rd!", role="donor", first_name="Private Donor")
        self.profile = DonorProfile.objects.create(user=self.donor, blood_group="O-", city="Kochi", emergency_opt_in=True, available_to_contact=True)
        self.request = BloodRequest.objects.create(hospital=self.hospital, blood_group="A+", component="rbc",
            units_requested=1, needed_by=timezone.now() + timedelta(hours=2), urgency="emergency")

    def test_inventory_matches_are_available_and_checked_first(self):
        unit = BloodUnit.objects.create(bank=self.bank, blood_group="O-", component="rbc",
            collected_on=timezone.localdate()-timedelta(days=1), expiry_date=timezone.localdate()+timedelta(days=10), status="available")
        self.assertEqual(match_inventory(self.request)[0]["unit"], unit)

    def test_donor_contact_remains_masked_until_consent(self):
        offer = request_donor_contact(self.request.pk, self.profile.pk, self.hospital, self.hospital_user)
        self.client.login(username="hospital", password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("smart_matching:emergency", args=[self.request.pk]))
        self.assertContains(response, "Donor contact masked")
        self.assertNotContains(response, self.donor.email)
        self.client.logout()
        self.client.login(username="donor", password="Str0ng-Passw0rd!")
        response = self.client.post(reverse("smart_matching:respond", args=[offer.pk]), {"decision": "accept"})
        self.assertEqual(response.status_code, 302)
        self.client.logout()
        self.client.login(username="hospital", password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("smart_matching:emergency", args=[self.request.pk]))
        self.assertContains(response, self.donor.email)
        offer.refresh_from_db()
        self.assertEqual(offer.status, EmergencyDonorOffer.Status.ACCEPTED)

    def test_non_emergency_request_cannot_contact_donors(self):
        self.request.urgency = "routine"
        self.request.save(update_fields=["urgency"])
        self.client.login(username="hospital", password="Str0ng-Passw0rd!")
        response = self.client.get(reverse("smart_matching:emergency", args=[self.request.pk]))
        self.assertEqual(response.status_code, 403)
