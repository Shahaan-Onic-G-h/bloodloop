from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.audit.services import audit
from apps.notifications.services import notify
from .models import DonationAppointment, DonationCamp


@transaction.atomic
def book_appointment(donor, bank, appointment_at, camp=None, note=""):
    if donor.role != "donor" or not donor.is_active or not bank.user.is_verified:
        raise ValidationError("Only active donors can book at verified banks.")
    if donor.is_demo != bank.is_demo or bank.user.is_demo != bank.is_demo or (camp and camp.is_demo != bank.is_demo):
        raise ValidationError("Simulation and operational appointments cannot be mixed.")
    if appointment_at <= timezone.now():
        raise ValidationError("Choose a future appointment time.")
    if camp and (camp.bank_id != bank.pk or not camp.is_active):
        raise ValidationError("Choose an active camp at this bank.")
    if camp and not camp.starts_at <= appointment_at <= camp.ends_at:
        raise ValidationError("Choose an appointment time within the selected camp hours.")
    if camp and camp.appointments.filter(status__in=["pending", "approved"]).count() >= camp.capacity:
        raise ValidationError("This camp is full.")
    appt = DonationAppointment.objects.create(donor=donor, bank=bank, camp=camp, appointment_at=appointment_at, donor_note=note[:300], is_demo=donor.is_demo or bank.is_demo)
    audit("donation.appointment_booked", donor, appt)
    notify(bank.user, "Donation appointment requested", f"A donor requested a donation appointment at {bank.name}.")
    return appt


@transaction.atomic
def decide_appointment(appointment_id, bank, user, decision, note=""):
    appt = DonationAppointment.objects.select_for_update().get(pk=appointment_id, bank=bank)
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff of this bank may update appointments.")
    if appt.status != DonationAppointment.Status.PENDING or decision not in ["approve", "decline"]:
        raise ValidationError("This appointment is no longer awaiting review.")
    appt.status = DonationAppointment.Status.APPROVED if decision == "approve" else DonationAppointment.Status.DECLINED
    appt.staff_note = note[:300]
    appt.save(update_fields=["status", "staff_note", "updated_at"])
    audit(f"donation.appointment_{appt.status}", user, appt)
    notify(appt.donor, "Donation appointment update", f"Your appointment at {bank.name} was {appt.get_status_display().lower()}.")
    return appt


@transaction.atomic
def complete_appointment(appointment_id, bank, user, unit_id):
    from apps.inventory.models import BloodUnit
    appt = DonationAppointment.objects.select_for_update().get(pk=appointment_id, bank=bank, status=DonationAppointment.Status.APPROVED)
    unit = BloodUnit.objects.select_for_update().get(pk=unit_id, bank=bank, donor=appt.donor)
    if unit.collected_on != appt.appointment_at.date():
        raise ValidationError("The linked donation must have the appointment collection date.")
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff may complete donation appointments.")
    appt.status = DonationAppointment.Status.COMPLETED
    appt.save(update_fields=["status", "updated_at"])
    from apps.donors.models import DonorProfile
    DonorProfile.objects.filter(user=appt.donor).update(last_donation_date=unit.collected_on)
    audit("donation.appointment_completed", user, appt, details={"unit_id": unit.pk})
    notify(appt.donor, "Donation recorded", f"Your donation on {unit.collected_on} has been recorded by {bank.name}.")
    return appt


@transaction.atomic
def create_camp(bank, user, **fields):
    if user.role != "blood_bank" or user.bank.pk != bank.pk or not user.is_verified:
        raise ValidationError("Only verified staff may create donation camps.")
    if user.is_demo != bank.is_demo:
        raise ValidationError("Simulation and operational camps cannot be mixed.")
    if fields["ends_at"] <= fields["starts_at"] or fields["capacity"] < 1:
        raise ValidationError("Camp end time must follow start time and capacity must be positive.")
    camp = DonationCamp.objects.create(bank=bank, is_demo=bank.is_demo, **fields)
    audit("donation.camp_created", user, camp)
    return camp
