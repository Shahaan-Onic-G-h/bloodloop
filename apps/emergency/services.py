from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import User
from apps.audit.services import audit
from apps.notifications.services import notify_many
from .models import EmergencyEvent


@transaction.atomic
def create_event(user, event_type, region, description="", is_demo=False):
    if user.role != "admin" or event_type not in EmergencyEvent.EventType.values or not region.strip():
        raise ValidationError("Choose a valid event type and region.")
    event = EmergencyEvent.objects.create(created_by=user, event_type=event_type, region=region.strip()[:100], description=description[:500], is_demo=is_demo or user.is_demo)
    audit("emergency.created", user, event, details={"region": event.region})
    return event


@transaction.atomic
def broadcast_event(event_id, user):
    event = EmergencyEvent.objects.select_for_update().get(pk=event_id, status=EmergencyEvent.Status.OPEN)
    if user.role != "admin":
        raise ValidationError("Only administrators may broadcast an emergency alert.")
    if event.broadcast_at:
        raise ValidationError("This emergency alert has already been broadcast.")
    banks = User.objects.filter(role="blood_bank", is_verified=True, is_active=True, is_demo=event.is_demo)
    donors = User.objects.filter(role="donor", is_active=True, is_demo=event.is_demo,
        donor_profile__is_demo=event.is_demo, donor_profile__emergency_opt_in=True, donor_profile__available_to_contact=True)
    notify_many(banks | donors, f"Emergency alert: {event.get_event_type_display()}",
        f"Emergency coordination is active in {event.region}. {event.description}", "/dashboard/hospital/radar/")
    event.broadcast_at = timezone.now()
    event.save(update_fields=["broadcast_at", "updated_at"])
    audit("emergency.broadcast", user, event, details={"region": event.region})
