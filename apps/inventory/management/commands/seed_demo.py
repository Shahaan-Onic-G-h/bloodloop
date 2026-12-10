import random
from datetime import date, datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import transaction
from django.test.utils import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.bloodbanks.models import BloodBank
from apps.blood_exchange.models import ExchangeOffer
from apps.blood_exchange.services import create_offer, request_exchange, approve_exchange
from apps.blood_requests.models import BloodRequest
from apps.blood_requests.services import create_blood_request, reserve_unit, approve_match, dispatch_match
from apps.cold_chain.models import ColdChainLimit, TemperatureReading
from apps.cold_chain.services import save_limits, record_simulated_reading, quarantine_unit
from apps.donations.models import DonationAppointment, DonationCamp
from apps.donations.services import book_appointment, create_camp
from apps.donors.models import DonorProfile
from apps.donors.services import update_rare_preferences, verify_rare_donor
from apps.emergency.models import EmergencyEvent
from apps.emergency.services import create_event, broadcast_event
from apps.hospitals.models import Hospital
from apps.inventory.choices import BloodGroup, Component, Status
from apps.inventory.models import BloodTest, BloodUnit, InventoryMovement
from apps.inventory.services import record_test, register_unit, transition
from apps.smart_matching.services import donor_candidates, request_donor_contact, respond_to_offer
from apps.tracking.models import BloodDispatch
from apps.tracking.services import confirm_receipt, record_journey_event
from apps.audit.services import audit


CITIES = [
    ("Kochi", 9.9312, 76.2673),
    ("Kottayam", 9.5916, 76.5222),
    ("Thrissur", 10.5276, 76.2144),
    ("Kozhikode", 11.2588, 75.7804),
    ("Thiruvananthapuram", 8.5241, 76.9366),
    ("Kannur", 11.8745, 75.3704),
    ("Kollam", 8.8932, 76.6141),
    ("Alappuzha", 9.4981, 76.3388),
    ("Palakkad", 10.7867, 76.6548),
    ("Kasaragod", 12.4996, 74.9869),
    ("Mysuru", 12.2958, 76.6394),
    ("Mangaluru", 12.9141, 74.8560),
    ("Coimbatore", 11.0168, 76.9558),
    ("Bengaluru", 12.9716, 77.5946),
    ("Chennai", 13.0827, 80.2707),
    ("Madurai", 9.9252, 78.1198),
    ("Tiruchirappalli", 10.7905, 78.7047),
    ("Salem", 11.6643, 78.1460),
    ("Tirunelveli", 8.7139, 77.7567),
    ("Vellore", 12.9165, 79.1325),
    ("Erode", 11.3410, 77.7172),
    ("Thanjavur", 10.7870, 79.1378),
    ("Dindigul", 10.3673, 77.9803),
]


class Command(BaseCommand):
    help = "Create a larger, isolated, clearly flagged BLOODLOOP simulation dataset."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="Demo-Passw0rd!", help="Password assigned to all demo accounts.")

    def demo_user(self, username, role, name, password):
        user, _ = User.objects.get_or_create(username=username, defaults={
            "email": f"{username}@example.invalid", "role": role, "is_verified": True,
            "is_demo": True, "first_name": name,
        })
        user.email = f"{username}@example.invalid"
        user.role, user.is_verified, user.is_demo = role, True, True
        user.first_name = name
        user.phone = ""
        user.set_password(password)
        user.save()
        return user

    def demo_bank(self, index, password):
        city, lat, lon = CITIES[index - 1]
        staff = self.demo_user(f"demo_bank{index}", "blood_bank", f"{city} Blood Centre", password)
        bank, _ = BloodBank.objects.get_or_create(user=staff, defaults={
            "name": f"{city} Blood Centre", "city": city,
            "address": f"Health District, {city}", "license_no": f"SIM-LIC-{index:04d}",
            "latitude": lat, "longitude": lon, "is_demo": True,
        })
        bank.name, bank.city = f"{city} Blood Centre", city
        bank.address, bank.license_no = f"Health District, {city}", f"SIM-LIC-{index:04d}"
        bank.latitude, bank.longitude, bank.is_demo = lat, lon, True
        bank.save()
        return staff, bank

    def demo_hospital(self, index, password):
        city, lat, lon = CITIES[(index - 1) % len(CITIES)]
        username = "demo_hospital" if index == 1 else f"demo_hospital{index}"
        name = f"{city} General Hospital {((index - 1) // len(CITIES)) + 1}"
        staff = self.demo_user(username, "hospital", name, password)
        hospital, _ = Hospital.objects.get_or_create(user=staff, defaults={
            "name": name, "city": city, "address": f"Health Avenue, {city}",
            "latitude": lat + ((index % 3) * 0.006), "longitude": lon + ((index % 4) * 0.005),
            "is_demo": True,
        })
        hospital.name, hospital.city, hospital.address, hospital.is_demo = name, city, f"Health Avenue, {city}", True
        hospital.latitude = lat + ((index % 3) * 0.006)
        hospital.longitude = lon + ((index % 4) * 0.005)
        hospital.save()
        return staff, hospital

    def demo_donor(self, index, password, rng):
        username = "demo_donor" if index == 1 else f"demo_donor{index:02d}"
        name = f"Donor {index:02d}"
        user = self.demo_user(username, "donor", name, password)
        city, _, _ = CITIES[(index - 1) % len(CITIES)]
        group = BloodGroup.values[(index * 5) % len(BloodGroup.values)]
        profile, _ = DonorProfile.objects.get_or_create(user=user, defaults={
            "blood_group": group, "city": city, "is_demo": True,
        })
        profile.blood_group, profile.city = group, city
        profile.is_demo = True
        profile.emergency_opt_in = index % 3 != 0
        profile.available_to_contact = index % 7 != 0
        profile.save()
        return user, profile

    def make_unit(self, bank, staff, group, component, donor=None, expiry_days=28, complete_testing=True, audited=True):
        today = timezone.localdate()
        fields = dict(donor=donor, blood_group=group, component=component,
            collected_on=today - timedelta(days=2), expiry_date=today + timedelta(days=expiry_days),
            storage_location="Storage area A", is_demo=True)
        if not audited:
            unit = BloodUnit.objects.create(bank=bank, status=Status.AVAILABLE, **fields)
            BloodTest.objects.bulk_create([
                BloodTest(unit=unit, test_type=test_type, result="passed", tested_by=staff,
                    notes="SIMULATION fixture only; not a laboratory result.", is_demo=True)
                for test_type in ("ABO_RH", "TTI")
            ])
            InventoryMovement.objects.create(unit=unit, from_status="", to_status=Status.AVAILABLE,
                performed_by=staff, note="SIMULATION baseline stock fixture; no live collection.", is_demo=True)
            return unit
        unit = register_unit(bank, staff, **fields)
        transition(unit.pk, bank, Status.TESTING, staff, "Simulation testing stage")
        record_test(unit.pk, bank, staff, "ABO_RH", "passed", "SIMULATION DATA")
        if complete_testing:
            record_test(unit.pk, bank, staff, "TTI", "passed", "SIMULATION DATA")
            transition(unit.pk, bank, Status.AVAILABLE, staff, "Simulation workflow: tests marked passed")
            record_journey_event(unit.pk, bank, staff, "processing", "SIMULATION component processing record")
            record_journey_event(unit.pk, bank, staff, "storage", "SIMULATION storage record")
        return unit

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        rng = random.Random(20261207)
        today = timezone.localdate()
        admin = self.demo_user("admin", "admin", "BLOODLOOP Administrator", password)

        donors = [self.demo_donor(i, password, rng) for i in range(1, 121)]
        hospitals = [self.demo_hospital(i, password) for i in range(1, 31)]
        banks = [self.demo_bank(i, password) for i in range(1, len(CITIES) + 1)]
        hospital_by_city = {hospital.city: (staff, hospital) for staff, hospital in hospitals}

        # A useful mix of stock across every group and component, with FEFO examples.
        used_donors = set(BloodUnit.objects.filter(is_demo=True, donor__isnull=False).values_list("donor_id", flat=True))
        for bank_index, (staff, bank) in enumerate(banks):
            city_donors = [user for user, profile in donors if profile.city == bank.city and user.pk not in used_donors]
            donor_cursor = 0
            for group in BloodGroup.values:
                for component in Component.values:
                    target = 15 if (group, component) == ("O+", Component.RBC) else 1
                    current = bank.units.filter(is_demo=True, blood_group=group, component=component).count()
                    for unit_index in range(current, target):
                        donor = None
                        if unit_index == current and donor_cursor < len(city_donors):
                            donor = city_donors[donor_cursor]
                            donor_cursor += 1
                            used_donors.add(donor.pk)
                        expiry_days = [1, 3, 5, 7, 10, 14, 21, 28, 35, 42][(unit_index + bank_index) % 10]
                        unit = self.make_unit(bank, staff, group, component, donor=donor,
                            expiry_days=expiry_days, audited=(unit_index == current == 0 and (group, component) == ("O+", Component.RBC)))
                        if donor:
                            appointment_at = timezone.make_aware(datetime.combine(unit.collected_on, time(10)))
                            DonationAppointment.objects.get_or_create(donor=donor, bank=bank,
                                appointment_at=appointment_at, is_demo=True, defaults={
                                    "status": DonationAppointment.Status.COMPLETED,
                                    "staff_note": "SIMULATION record; eligibility decision is outside this application.",
                                })
                            DonorProfile.objects.filter(user=donor).update(last_donation_date=unit.collected_on)
            if not bank.units.filter(is_demo=True, status=Status.TESTING).exists():
                self.make_unit(bank, staff, "A-", Component.PLATELETS, expiry_days=28, complete_testing=False)
            if not bank.units.filter(is_demo=True, status=Status.DISCARDED).exists():
                disposed = self.make_unit(bank, staff, "B-", Component.WHOLE, expiry_days=35)
                transition(disposed.pk, bank, Status.DISCARDED, staff, "SIMULATION disposal exercise")

        # Historical demand is synthetic fixture data. Bulk insert keeps the demo
        # practical at network scale; append one audit summary for the seeding action.
        start_week = today - timedelta(days=today.weekday() + 7 * 12)
        case_counter = 0
        existing_refs = {row.patient_reference: row for row in BloodRequest.objects.filter(is_demo=True,
            patient_reference__startswith="SIM-").select_related("hospital")}
        historical_requests = []
        historical_updates = []
        for bank_staff, bank in banks:
            hospital_staff, hospital = hospital_by_city[bank.city]
            for week_no in range(12):
                for group in BloodGroup.values:
                    case_counter += 1
                    created_at = timezone.make_aware(datetime.combine(
                        start_week + timedelta(weeks=week_no, days=2), time(10)))
                    case_ref = f"SIM-{bank.pk:02d}-{week_no + 1:02d}-{group.replace('+', 'P').replace('-', 'N')}"
                    existing = existing_refs.get(case_ref)
                    if existing:
                        # Older seed versions could attach a historical row to a
                        # different city's hospital after the demo network grew.
                        existing.hospital = hospital
                        existing.units_requested = 1 + ((week_no + case_counter) % 3)
                        existing.needed_by = created_at + timedelta(days=3)
                        existing.urgency = "routine"
                        existing.status = BloodRequest.Status.CANCELLED
                        existing.notes = "Historical simulation demand record; no live patient or stock movement."
                        existing.created_at = created_at
                        historical_updates.append(existing)
                        continue
                    historical_requests.append(BloodRequest(hospital=hospital, blood_group=group,
                        component=Component.RBC, units_requested=1 + ((week_no + case_counter) % 3),
                        patient_reference=case_ref, needed_by=created_at + timedelta(days=3), urgency="routine",
                        status=BloodRequest.Status.CANCELLED,
                        notes="Historical simulation demand record; no live patient or stock movement.",
                        created_at=created_at, is_demo=True))
        if historical_requests:
            BloodRequest.objects.bulk_create(historical_requests, batch_size=500)
            audit("simulation.historical_demand_seeded", admin, details={"records": len(historical_requests)})
        if historical_updates:
            BloodRequest.objects.bulk_update(historical_updates,
                ["hospital", "units_requested", "needed_by", "urgency", "status", "notes", "created_at"], batch_size=500)
            audit("simulation.historical_demand_refreshed", admin,
                details={"records": len(historical_updates), "simulation_only": True})

        # Current open requests, including emergency scenarios at multiple hospitals.
        emergency_requests = []
        for index, (hospital_staff, hospital) in enumerate(hospitals, start=1):
            urgency = "emergency" if index % 3 == 0 else ("urgent" if index % 3 == 1 else "routine")
            case_ref = f"SIM-CURRENT-{index:03d}"
            request_obj = BloodRequest.objects.filter(is_demo=True, patient_reference=case_ref).first()
            if request_obj is None:
                request_obj = create_blood_request(hospital, hospital_staff,
                    blood_group=BloodGroup.values[(index * 3) % len(BloodGroup.values)], component=Component.RBC,
                    units_requested=1 + index % 2, patient_reference=case_ref,
                    needed_by=timezone.now() + timedelta(hours=6 + index), urgency=urgency,
                    notes="Current simulated hospital request", is_demo=True)
            if urgency == "emergency":
                emergency_requests.append((hospital_staff, hospital, request_obj))

        # Keep one complete collection-to-receipt journey as an interactive example.
        hospital_staff, hospital = hospitals[0]
        bank_staff, bank = next((staff, item) for staff, item in banks if item.city == hospital.city)
        journey_ref = "SIM-JOURNEY-COMPLETE"
        journey_request = BloodRequest.objects.filter(is_demo=True, patient_reference=journey_ref).first()
        if journey_request is None:
            journey_request = create_blood_request(hospital, hospital_staff, blood_group="O+", component=Component.RBC,
                units_requested=1, patient_reference=journey_ref, needed_by=timezone.now() + timedelta(hours=10),
                urgency="urgent", notes="Complete simulation journey example", is_demo=True)
        if not journey_request.matches.exists():
            unit = bank.units.filter(is_demo=True, blood_group="O+", component=Component.RBC,
                status=Status.AVAILABLE, expiry_date__gte=today).first()
            if unit:
                match = reserve_unit(journey_request.pk, unit.pk, bank, bank_staff)
                approve_match(match.pk, bank, bank_staff)
                dispatch = dispatch_match(match.pk, bank, bank_staff, vehicle="SIMULATION van",
                    courier="Training courier", tracking_reference=f"SIM-{match.pk:06d}")
                confirm_receipt(dispatch.pk, hospital, hospital_staff,
                    {item.unit_id: "received" for item in dispatch.items.all()}, "Simulation receipt")

        # Simulation-only donor contact requests preserve the consent workflow.
        for hospital_staff, hospital, request_obj in emergency_requests[:4]:
            candidates = donor_candidates(request_obj)
            for candidate in candidates[:2]:
                try:
                    offer = request_donor_contact(request_obj.pk, candidate["profile"].pk, hospital, hospital_staff)
                    respond_to_offer(offer.pk, candidate["profile"].user,
                        "accept" if candidate is candidates[0] else "decline")
                except ValidationError:
                    continue

        # Rare donor list uses fictional phenotype codes and remains demo-scoped.
        rare_donors = [item for item in donors if item[1].blood_group in ("O-", "AB-")][:8]
        for user, profile in rare_donors:
            rare = update_rare_preferences(user, True, "SIM-PHENOTYPE-X")
            verify_rare_donor(rare.pk, admin, True)

        # Camps and appointments have future slots so users can exercise both sides.
        for bank_index, (bank_staff, bank) in enumerate(banks):
            camp = DonationCamp.objects.filter(bank=bank, is_demo=True, is_active=True,
                starts_at__gt=timezone.now()).first()
            if camp is None:
                start = timezone.now() + timedelta(days=8 + bank_index)
                camp = create_camp(bank, bank_staff, name=f"{bank.city} Community Camp",
                    address=f"Simulation Community Hall, {bank.city}", city=bank.city,
                    starts_at=start, ends_at=start + timedelta(hours=8), capacity=45)
            for offset in range(3):
                donor = donors[(bank_index * 5 + offset) % len(donors)][0]
                if not DonationAppointment.objects.filter(donor=donor, bank=bank, camp=camp, is_demo=True).exists():
                    book_appointment(donor, bank, camp.starts_at + timedelta(hours=1 + offset), camp,
                        "Simulation appointment request")

        # Open offers plus a pending inter-bank request keep exchange screens interactive.
        for index, (bank_staff, bank) in enumerate(banks):
            if ExchangeOffer.objects.filter(bank=bank, is_demo=True, status=ExchangeOffer.Status.OPEN).exists():
                continue
            unit = bank.units.filter(is_demo=True, status=Status.AVAILABLE, expiry_date__gte=today).exclude(
                exchange_offer_item__isnull=False).order_by("expiry_date").first()
            if unit:
                offer = create_offer(bank, bank_staff, [unit.pk], "Simulation surplus offer; approval required")
                requester_staff, requester_bank = banks[(index + 1) % len(banks)]
                request_exchange(offer.pk, requester_bank, requester_staff, "Simulation exchange request")

        # Simulated readings use explicitly artificial limits, never clinical defaults.
        for bank_staff, bank in banks:
            if not ColdChainLimit.objects.filter(bank=bank, component=Component.RBC).exists():
                save_limits(bank, bank_staff, Component.RBC, "0", "1")
            if not TemperatureReading.objects.filter(bank=bank, is_demo=True, alert__isnull=False).exists():
                record_simulated_reading(bank, bank_staff, Component.RBC, "2.5", is_demo=True)
            reading = bank.temperature_readings.filter(is_demo=True, alert__status="open").select_related("alert").first()
            if reading and not reading.alert.quarantined_units.exists():
                unit = bank.units.filter(is_demo=True, component=Component.RBC, status=Status.AVAILABLE).exclude(
                    exchange_offer_item__isnull=False).first()
                if unit:
                    quarantine_unit(reading.alert.pk, unit.pk, bank, bank_staff, "SIMULATION excursion exercise")

        # Broadcast one scenario per region in the demo network.
        for index, (event_type, region) in enumerate([
            ("accident", "Central Kerala Region"),
            ("flood", "Coastal Kerala Region"),
            ("other", "Network Drill"),
        ]):
            event = EmergencyEvent.objects.filter(is_demo=True, region=region).first()
            if event is None:
                event = create_event(admin, event_type, region,
                    "Fictional coordination exercise. No real emergency.", is_demo=True)
            if not event.broadcast_at and index == 0:
                broadcast_event(event.pk, admin)

        inventory_count = BloodUnit.objects.filter(is_demo=True, bank__is_demo=True).count()
        self.stdout.write(self.style.SUCCESS(
            f"Simulation data ready: {len(donors)} donors, {len(hospitals)} hospitals, {len(banks)} blood banks, "
            f"{inventory_count} fictional blood units, historical demand, active cases, appointments, exchanges, "
            "emergency drills, cold-chain alerts, and a tracked journey."
        ))
        self.stdout.write("All accounts use the password supplied with --password (default: Demo-Passw0rd!).")
