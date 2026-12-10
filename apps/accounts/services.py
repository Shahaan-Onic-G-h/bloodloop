from django.core.exceptions import ValidationError
from django.db import transaction
from .models import User


@transaction.atomic
def decide_verification(user_id, admin_user, action, request=None):
    user = User.objects.select_for_update().get(pk=user_id, role__in=[User.Role.HOSPITAL, User.Role.BLOOD_BANK])
    if admin_user.role != User.Role.ADMIN or user.is_demo != admin_user.is_demo or action not in ("approve", "reject"):
        raise ValidationError("Invalid verification action.")
    if action == "approve":
        user.is_verified = True
    else:
        user.is_active = False
    user.save(update_fields=["is_verified", "is_active", "updated_at"])
    from apps.audit.services import audit
    from apps.notifications.services import notify
    audit("institution.verified" if action == "approve" else "institution.rejected", admin_user, user, request=request)
    notify(user, "Institution verification result", "Your BLOODLOOP institution account has been verified." if action == "approve" else "Your institution account was not approved and has been deactivated.")
    return user


@transaction.atomic
def set_user_active(target_id, admin_user, active):
    target = User.objects.select_for_update().get(pk=target_id)
    if admin_user.role != User.Role.ADMIN or target.pk == admin_user.pk or target.is_demo != admin_user.is_demo:
        raise ValidationError("You cannot update this account.")
    target.is_active = bool(active)
    target.save(update_fields=["is_active", "updated_at"])
    from apps.audit.services import audit
    audit("user.activated" if active else "user.deactivated", admin_user, target)
    return target
