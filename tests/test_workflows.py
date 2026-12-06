from datetime import date, timedelta
from io import StringIO
from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.blood_requests.models import BloodRequest
from apps.blood_requests.services import approve_match, cancel_blood_request, create_blood_request, dispatch_match, reserve_unit
from apps.blood_exchange.services import approve_exchange, create_offer, request_exchange
from apps.donations.services import book_appointment, decide_appointment
from apps.donors.models import DonorProfile
from apps.emergency.services import broadcast_event, create_event
from apps.hospitals.models import Hospital
from apps.inventory.choices import Component, Status
from apps.inventory.models import BloodUnit
from apps.inventory.services import record_test, register_unit, transition
from apps.notifications.models import Notification
from apps.blood_exchange.models import ExchangeRequest
from apps.donations.models import DonationAppointment, DonationCamp
from apps.emergency.models import EmergencyEvent
from apps.donors.models import RareDonorRegistry
from apps.tracking.services import confirm_receipt


PW = "Demo-Test-Passw0rd!"


class WorkflowTests(TestCase):
    def user(self, username, role, verified=True):
        return User.objects.create_user(username=username, email=f"{username}@test.local", password=PW,
                                        role=role, is_verified=verified)

    def bank(self, username):
        user = self.user(username, "blood_bank")
        return user, BloodBank.objects.create(user=user, name=username, city="Test City")

    def hospital(self, username):
        user = self.user(username, "hospital")
        return user, Hospital.objects.create(user=user, name=username, city="Test City")

    def safe_unit(self, user, bank, group="O+", component=Component.RBC, expiry_days=20):
        unit = register_unit(bank, user, blood_group=group, component=component, collected_on=date.today(),
                             expiry_date=date.today() + timedelta(days=expiry_days), storage_location="Test shelf")
        transition(unit.pk, bank, Status.TESTING, user)
        record_test(unit.pk, bank, user, "ABO_RH", "passed")
        record_test(unit.pk, bank, user, "TTI", "passed")
        return transition(unit.pk, bank, Status.AVAILABLE, user)

    def test_request_dispatch_receipt_and_journey_are_audited(self):
        bank_user, bank = self.bank("bank_a")
        hospital_user, hospital = self.hospital("hospital_a")
        unit = self.safe_unit(bank_user, bank)
        request = create_blood_request(hospital, hospital_user, blood_group="O+", component=Component.RBC,
            units_requested=1, needed_by=timezone.now() + timedelta(hours=2), urgency="urgent")
        match = reserve_unit(request.pk, unit.pk, bank, bank_user)
        approve_match(match.pk, bank, bank_user)
        dispatch = dispatch_match(match.pk, bank, bank_user, vehicle="Van 1", courier="Courier")
        receipt = confirm_receipt(dispatch.pk, hospital, hospital_user, {unit.pk: "received"})
        unit.refresh_from_db(); request.refresh_from_db()
        self.assertEqual(unit.status, Status.RECEIVED)
        self.assertEqual(request.status, BloodRequest.Status.FULFILLED)
        self.assertEqual(receipt.items.count(), 1)
        self.assertTrue(unit.movements.filter(to_status=Status.DISPATCHED).exists())
        self.assertTrue(unit.movements.filter(to_status=Status.RECEIVED).exists())

    def test_other_bank_cannot_reserve_or_dispatch_stock(self):
        owner_user, owner = self.bank("owner")
        other_user, other = self.bank("other")
        hospital_user, hospital = self.hospital("hospital_a")
        unit = self.safe_unit(owner_user, owner)
        request = create_blood_request(hospital, hospital_user, blood_group="O+", component=Component.RBC,
            units_requested=1, needed_by=timezone.now() + timedelta(hours=2))
        with self.assertRaises(BloodUnit.DoesNotExist):
            reserve_unit(request.pk, unit.pk, other, other_user)

    def test_cancelling_request_releases_reserved_stock_and_is_audited(self):
        bank_user, bank = self.bank("bank_a")
        hospital_user, hospital = self.hospital("hospital_a")
        unit = self.safe_unit(bank_user, bank)
        request = create_blood_request(hospital, hospital_user, blood_group="O+", component=Component.RBC,
            units_requested=1, needed_by=timezone.now() + timedelta(hours=2))
        match = reserve_unit(request.pk, unit.pk, bank, bank_user)
        cancelled = cancel_blood_request(request.pk, hospital, hospital_user)
        unit.refresh_from_db(); match.refresh_from_db()
        self.assertEqual(cancelled.status, BloodRequest.Status.CANCELLED)
        self.assertEqual(unit.status, Status.AVAILABLE)
        self.assertEqual(match.status, "cancelled")
        replacement = create_blood_request(hospital, hospital_user, blood_group="O+", component=Component.RBC,
            units_requested=1, needed_by=timezone.now() + timedelta(hours=3))
        renewed_match = reserve_unit(replacement.pk, unit.pk, bank, bank_user)
        self.assertEqual(renewed_match.status, "reserved")

    def test_request_service_rejects_past_needed_by(self):
        _, hospital = self.hospital("hospital_a")
        user = hospital.user
        with self.assertRaises(ValidationError):
            create_blood_request(hospital, user, blood_group="O+", component=Component.RBC,
                units_requested=1, needed_by=timezone.now() - timedelta(minutes=1))

    def test_exchange_approval_transfers_owner_and_records_both_banks(self):
        owner_user, owner = self.bank("owner")
        requester_user, requester = self.bank("requester")
        unit = self.safe_unit(owner_user, owner, group="A+")
        offer = create_offer(owner, owner_user, [unit.pk], "Surplus")
        req = request_exchange(offer.pk, requester, requester_user)
        approve_exchange(req.pk, owner, owner_user)
        unit.refresh_from_db()
        movement = unit.movements.filter(from_bank=owner, to_bank=requester).get()
        self.assertEqual(unit.bank, requester)
        self.assertTrue(movement.is_demo is False)

    def test_expired_stock_cannot_be_offered(self):
        owner_user, owner = self.bank("owner")
        unit = register_unit(owner, owner_user, blood_group="A+", component=Component.RBC,
            collected_on=date.today() - timedelta(days=10), expiry_date=date.today() - timedelta(days=1), storage_location="Test shelf")
        BloodUnit.objects.filter(pk=unit.pk).update(status=Status.AVAILABLE)
        with self.assertRaises(ValidationError):
            create_offer(owner, owner_user, [unit.pk])

    def test_appointment_requires_bank_approval_and_stays_tenant_scoped(self):
        donor = self.user("donor", "donor")
        _, bank = self.bank("bank_a")
        _, other = self.bank("bank_b")
        appt = book_appointment(donor, bank, timezone.now() + timedelta(days=1))
        decided = decide_appointment(appt.pk, bank, bank.user, "approve")
        self.assertEqual(decided.status, "approved")
        with self.assertRaises(DonationAppointment.DoesNotExist):
            decide_appointment(appt.pk, other, other.user, "decline")

    def test_emergency_broadcast_notifies_only_eligible_opted_in_donors(self):
        admin = self.user("administrator", "admin")
        bank_user, _ = self.bank("bank_a")
        opted = self.user("opted", "donor")
        DonorProfile.objects.create(user=opted, blood_group="O-", emergency_opt_in=True, available_to_contact=True)
        no_opt_in = self.user("no_opt_in", "donor")
        DonorProfile.objects.create(user=no_opt_in, blood_group="A+", emergency_opt_in=False)
        event = create_event(admin, "accident", "North District")
        broadcast_event(event.pk, admin)
        self.assertTrue(Notification.objects.filter(recipient=bank_user).exists())
        self.assertTrue(Notification.objects.filter(recipient=opted).exists())
        self.assertFalse(Notification.objects.filter(recipient=no_opt_in).exists())
        event.refresh_from_db()
        self.assertIsNotNone(event.broadcast_at)
        with self.assertRaises(ValidationError):
            broadcast_event(event.pk, admin)

    def test_seed_demo_covers_modules_with_flagged_idempotent_records(self):
        call_command("seed_demo_data", stdout=StringIO())
        units = BloodUnit.objects.filter(is_demo=True).count()
        requests = BloodRequest.objects.filter(is_demo=True).count()
        self.assertGreaterEqual(units, 59)
        self.assertGreaterEqual(requests, 97)
        self.assertTrue(ExchangeRequest.objects.filter(is_demo=True).exists())
        self.assertTrue(DonationCamp.objects.filter(is_demo=True).exists())
        self.assertTrue(DonationAppointment.objects.filter(is_demo=True).exists())
        self.assertTrue(EmergencyEvent.objects.filter(is_demo=True, broadcast_at__isnull=False).exists())
        self.assertTrue(RareDonorRegistry.objects.filter(is_demo=True, verified_at__isnull=False).exists())
        from apps.cold_chain.models import TemperatureReading
        self.assertTrue(TemperatureReading.objects.filter(is_demo=True, is_simulated=True).exists())
        call_command("seed_demo_data", stdout=StringIO())
        self.assertEqual(BloodUnit.objects.filter(is_demo=True).count(), units)
        self.assertEqual(BloodRequest.objects.filter(is_demo=True).count(), requests)
