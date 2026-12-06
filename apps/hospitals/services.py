from django.core.exceptions import ValidationError
from django.db import transaction

from apps.audit.services import audit
from .models import Hospital


@transaction.atomic
def update_hospital_profile(hospital, user, **fields):
    if user.role != "hospital" or hospital.user_id != user.pk:
        raise ValidationError("Hospital staff may only update their own hospital profile.")
    for key, value in fields.items():
        setattr(hospital, key, value)
    hospital.save(update_fields=[*fields.keys(), "updated_at"])
    audit("hospital.profile_updated", user, hospital)
    return hospital
