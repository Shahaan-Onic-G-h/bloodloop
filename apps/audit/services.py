from django.db import models, transaction

from .models import AuditChainHead, AuditLog, hash_payload

GENESIS_HASH = "0" * 64


def _payload(row):
    return {"id": row.pk, "user_id": row.user_id, "action": row.action,
        "object_type": row.object_type, "object_id": row.object_id,
        "ip_address": row.ip_address, "details": row.details, "is_demo": row.is_demo,
        "created_at": row.created_at.isoformat(), "previous_hash": row.previous_hash}


@transaction.atomic
def audit(action, user=None, obj=None, request=None, details=None):
    head = AuditChainHead.objects.select_for_update().get(pk=1)
    ip = None
    if request:
        ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")
    row = AuditLog(user=user if getattr(user, "is_authenticated", False) else None,
        action=action, object_type=obj.__class__.__name__ if obj else "",
        object_id=str(obj.pk) if obj and getattr(obj, "pk", None) else "", ip_address=ip,
        details=details or {}, is_demo=bool(getattr(obj, "is_demo", False) or getattr(user, "is_demo", False)),
        previous_hash=head.last_hash)
    row._chain_write = True
    row.save(force_insert=True)
    digest = hash_payload(_payload(row))
    # Update only the digest column via the base queryset; application-level
    # model saves and ordinary queryset mutations remain prohibited.
    models.QuerySet.update(AuditLog._base_manager.filter(pk=row.pk), entry_hash=digest)
    head.last_hash = digest
    head.save(update_fields=["last_hash", "updated_at"])
    row.entry_hash = digest
    return row


def verify_chain():
    previous = GENESIS_HASH
    checked = 0
    for row in AuditLog.objects.all().order_by("pk").iterator():
        if row.previous_hash != previous:
            return {"valid": False, "checked": checked, "failed_id": row.pk, "reason": "previous hash mismatch"}
        expected = hash_payload(_payload(row))
        if row.entry_hash != expected:
            return {"valid": False, "checked": checked, "failed_id": row.pk, "reason": "entry hash mismatch"}
        previous = row.entry_hash
        checked += 1
    head = AuditChainHead.objects.filter(pk=1).values_list("last_hash", flat=True).first()
    if head != previous:
        return {"valid": False, "checked": checked, "failed_id": None, "reason": "chain head mismatch"}
    return {"valid": True, "checked": checked, "failed_id": None, "reason": "ok"}
