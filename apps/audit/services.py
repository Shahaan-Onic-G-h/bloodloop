from .models import AuditLog


def audit(action, user=None, obj=None, request=None, details=None):
    ip = None
    if request:
        ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")
    return AuditLog.objects.create(user=user if getattr(user, "is_authenticated", False) else None,
        action=action, object_type=obj.__class__.__name__ if obj else "",
        object_id=str(obj.pk) if obj and getattr(obj, "pk", None) else "", ip_address=ip,
        details=details or {}, is_demo=bool(getattr(obj, "is_demo", False) or getattr(user, "is_demo", False)))
