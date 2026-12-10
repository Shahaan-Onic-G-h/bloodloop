from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import DonorProfile, RareDonorRegistry


@transaction.atomic
def get_or_create_profile(user):
    if user.role != "donor":
        raise ValidationError("Only donors have donor profiles.")
    profile, _ = DonorProfile.objects.get_or_create(user=user)
    return profile


@transaction.atomic
def get_or_create_rare_registry(user):
    profile = get_or_create_profile(user)
    record, _ = RareDonorRegistry.objects.get_or_create(donor=user, defaults={"blood_group": profile.blood_group, "is_demo": user.is_demo})
    if user.is_demo and not record.is_demo:
        record.is_demo = True
        record.save(update_fields=["is_demo", "updated_at"])
    return profile, record


@transaction.atomic
def update_profile(user, cleaned_data):
    if user.role != "donor":
        raise ValidationError("Only donors may update donor profiles.")
    profile, _ = DonorProfile.objects.select_for_update().get_or_create(user=user)
    for field, value in cleaned_data.items():
        setattr(profile, field, value)
    profile.save()
    from apps.audit.services import audit
    audit("donor.profile_updated", user, profile, details={"emergency_opt_in": profile.emergency_opt_in})
    return profile


@transaction.atomic
def update_rare_preferences(user, opted_in, phenotype=""):
    profile = DonorProfile.objects.select_for_update().get(user=user)
    if user.role != "donor" or (opted_in and not profile.blood_group):
        raise ValidationError("Add your blood group before opting in to the rare donor registry.")
    record, _ = RareDonorRegistry.objects.select_for_update().get_or_create(donor=user, defaults={"blood_group": profile.blood_group, "is_demo": user.is_demo})
    record.blood_group = profile.blood_group
    record.phenotype = phenotype[:120]
    record.opted_in = opted_in
    record.is_demo = user.is_demo
    record.verified_by = None
    record.verified_at = None
    record.save()
    profile.rare_registry_opt_in = opted_in
    profile.save(update_fields=["rare_registry_opt_in", "updated_at"])
    from apps.audit.services import audit
    audit("donor.rare_registry_updated", user, record, details={"opted_in": opted_in})
    return record


@transaction.atomic
def verify_rare_donor(record_id, admin_user, approve):
    record = RareDonorRegistry.objects.select_for_update().get(pk=record_id)
    if admin_user.role != "admin" or record.is_demo != admin_user.is_demo or (approve and not record.opted_in):
        raise ValidationError("Only an administrator may verify an opted-in rare donor.")
    record.verified_by = admin_user if approve else None
    record.verified_at = timezone.now() if approve else None
    record.save(update_fields=["verified_by", "verified_at", "updated_at"])
    from apps.audit.services import audit
    audit("donor.rare_verified" if approve else "donor.rare_verification_removed", admin_user, record)
    return record
