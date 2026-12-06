import random
from datetime import date, datetime, time, timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.blood_requests.models import BloodRequest
from apps.blood_requests.services import create_blood_request, reserve_unit, approve_match, dispatch_match
from apps.blood_exchange.models import ExchangeOffer
from apps.blood_exchange.services import create_offer, request_exchange, approve_exchange
from apps.donations.models import DonationAppointment, DonationCamp
from apps.donations.services import book_appointment, create_camp
from apps.donors.models import DonorProfile
from apps.donors.services import update_rare_preferences, verify_rare_donor
from apps.emergency.models import EmergencyEvent
from apps.emergency.services import create_event, broadcast_event
from apps.hospitals.models import Hospital
from apps.inventory.choices import BloodGroup, Component, Status
from apps.inventory.services import record_test, register_unit, transition
from apps.tracking.models import BloodDispatch
from apps.tracking.services import confirm_receipt
from apps.tracking.services import record_journey_event
from apps.cold_chain.models import TemperatureReading
from apps.cold_chain.services import record_simulated_reading


class Command(BaseCommand):
    help = "Create idempotent, clearly flagged BLOODLOOP demo records (password: Demo-Passw0rd!)."

    def demo_user(self, username, email, role, first_name):
        user, created = User.objects.get_or_create(username=username, defaults={"email": email, "role": role,
            "is_verified": True, "is_demo": True, "first_name": first_name})
        user.email, user.role, user.is_verified, user.is_demo = email, role, True, True
        user.first_name = first_name
        user.set_password("Demo-Passw0rd!")
        user.save()
        return user

    def make_unit(self, bank, staff, group, component, donor=None, expiry_days=28):
        unit = register_unit(bank, staff, donor=donor, blood_group=group, component=component,
            collected_on=date.today() - timedelta(days=2), expiry_date=date.today() + timedelta(days=expiry_days),
            storage_location="DEMO refrigerator shelf", is_demo=True)
        transition(unit.pk, bank, Status.TESTING, staff, "Demo testing stage")
        record_test(unit.pk, bank, staff, "ABO_RH", "passed", "Demo record")
        record_test(unit.pk, bank, staff, "TTI", "passed", "Demo record")
        transition(unit.pk, bank, Status.AVAILABLE, staff, "Demo safety records passed")
        record_journey_event(unit.pk, bank, staff, "processing", "Flagged demo component processing")
        record_journey_event(unit.pk, bank, staff, "storage", "Flagged demo storage record")
        return unit

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        donor = self.demo_user("demo_donor", "demo_donor@demo.local", "donor", "DEMO Donor")
        donor_profile, _ = DonorProfile.objects.get_or_create(user=donor, defaults={"blood_group": "O-", "city": "Kochi", "is_demo": True})
        donor_profile.blood_group, donor_profile.emergency_opt_in = "O-", True
        donor_profile.is_demo = True
        donor_profile.save()
        hospital_user = self.demo_user("demo_hospital", "demo_hospital@demo.local", "hospital", "DEMO General Hospital")
        hospital, _ = Hospital.objects.get_or_create(user=hospital_user, defaults={"name": "DEMO General Hospital", "city": "Kochi", "latitude": 9.9312, "longitude": 76.2673, "is_demo": True})
        hospital.is_demo = True; hospital.save(update_fields=["is_demo"])
        banks = []
        for i, (name, city, lat, lon) in enumerate([
            ("DEMO City Blood Bank", "Kottayam", 9.5916, 76.5222),
            ("DEMO Regional Blood Centre", "Kochi", 9.9312, 76.2673)], 1):
            staff = self.demo_user(f"demo_bank{i}", f"demo_bank{i}@demo.local", "blood_bank", name)
            bank, _ = BloodBank.objects.get_or_create(user=staff, defaults={"name": name, "city": city, "latitude": lat, "longitude": lon, "is_demo": True})
            bank.is_demo = True; bank.save(update_fields=["is_demo"]); banks.append((staff, bank))
        admin = self.demo_user("demo_admin", "demo_admin@demo.local", "admin", "DEMO Administrator")

        rng = random.Random(7)
        for staff, bank in banks:
            if not bank.units.filter(is_demo=True).exists():
                for idx in range(29):
                    group = rng.choice(BloodGroup.values)
                    component = rng.choice(Component.values)
                    if idx == 0 and bank.pk == banks[0][1].pk:
                        group, component = "O+", Component.RBC
                    self.make_unit(bank, staff, group, component, expiry_days=rng.randint(2, 35))
                self.make_unit(bank, staff, "A+", Component.WHOLE, donor=donor, expiry_days=30)
        bank1_user, bank1 = banks[0]
        bank2_user, bank2 = banks[1]

        for staff, bank in banks:
            if not TemperatureReading.objects.filter(bank=bank, is_demo=True).exists():
                record_simulated_reading(bank, staff, Component.RBC, "4.0", is_demo=True)
                record_simulated_reading(bank, staff, Component.PLATELETS, "22.0", is_demo=True)

        # Give each group twelve weeks of explicitly flagged history for the forecast demo.
        if not BloodRequest.objects.filter(hospital=hospital, is_demo=True).exists():
            week = today - timedelta(days=today.weekday() + 7 * 12)
            for week_no in range(12):
                for group in BloodGroup.values:
                    created_at = timezone.make_aware(datetime.combine(week + timedelta(weeks=week_no, days=2), time(10)))
                    create_blood_request(hospital, hospital_user, blood_group=group, component=Component.RBC,
                        units_requested=1 + (week_no % 3), needed_by=created_at + timedelta(days=3), urgency="routine",
                        status=BloodRequest.Status.CANCELLED, notes="Flagged historical demonstration request",
                        created_at=created_at, is_demo=True)

        # A current request demonstrates reservation, dispatch, hospital receipt and unit journey.
        current = BloodRequest.objects.filter(hospital=hospital, is_demo=True,
            notes="Demo request for dispatch tracking", blood_group="O+", component=Component.RBC).order_by("created_at").first()
        if not current:
            current = create_blood_request(hospital, hospital_user, blood_group="O+", component=Component.RBC,
                units_requested=1, needed_by=timezone.now() + timedelta(hours=8), urgency="urgent",
                notes="Demo request for dispatch tracking", is_demo=True)
        match = current.matches.first()
        if not match:
            unit = bank1.units.filter(is_demo=True, blood_group="O+", component=Component.RBC, status=Status.AVAILABLE).first()
            if unit:
                match = reserve_unit(current.pk, unit.pk, bank1, bank1_user)
        if match and match.status == "reserved": approve_match(match.pk, bank1, bank1_user)
        if match and match.status == "approved" and not BloodDispatch.objects.filter(request=current, is_demo=True).exists():
            dispatch = dispatch_match(match.pk, bank1, bank1_user, vehicle="DEMO vehicle", courier="DEMO courier", tracking_reference=f"DEMO-{match.pk}")
            confirm_receipt(dispatch.pk, hospital, hospital_user, {item.unit_id: "received" for item in dispatch.items.all()}, "Flagged demo receipt")

        # Exchange workflow with explicit demo ownership history.
        available_for_exchange = bank1.units.filter(is_demo=True, status=Status.AVAILABLE).exclude(blood_group="O+").exclude(exchange_offer_item__isnull=False).first()
        if available_for_exchange and not ExchangeOffer.objects.filter(bank=bank1, is_demo=True).exists():
            offer = create_offer(bank1, bank1_user, [available_for_exchange.pk], "Flagged demonstration surplus offer")
            exchange = request_exchange(offer.pk, bank2, bank2_user, "Flagged demonstration exchange request")
            approve_exchange(exchange.pk, bank1, bank1_user)

        # Appointment, camp, rare donor opt-in and emergency broadcast examples.
        camp = DonationCamp.objects.filter(bank=bank1, is_demo=True, is_active=True, starts_at__gt=timezone.now()).first()
        if not camp:
            start = timezone.now() + timedelta(days=8)
            camp = create_camp(bank1, bank1_user, name="DEMO Community Donation Camp", address="Demo Community Hall",
                city=bank1.city, starts_at=start, ends_at=start + timedelta(hours=8), capacity=30)
        if camp and not DonationAppointment.objects.filter(donor=donor, is_demo=True).exists():
            book_appointment(donor, bank1, camp.starts_at + timedelta(hours=1), camp, "Flagged demo appointment")
        rare = update_rare_preferences(donor, True, "Demo phenotype record")
        verify_rare_donor(rare.pk, admin, True)
        event = EmergencyEvent.objects.filter(is_demo=True).first()
        if not event:
            event = create_event(admin, "accident", "Kochi demo region", "Flagged demonstration emergency event", is_demo=True)
        if not event.broadcast_at:
            broadcast_event(event.pk, admin)
        self.stdout.write("Demo data ready: demo_bank1, demo_bank2, demo_hospital, demo_donor, demo_admin (password Demo-Passw0rd!).")
