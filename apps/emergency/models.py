from django.conf import settings
from django.db import models


class EmergencyEvent(models.Model):
    class EventType(models.TextChoices):
        FLOOD = "flood", "Flood"
        ACCIDENT = "accident", "Accident"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    event_type = models.CharField(max_length=12, choices=EventType.choices)
    region = models.CharField(max_length=100, db_index=True)
    description = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    broadcast_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="emergency_events")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "emergency_events"
