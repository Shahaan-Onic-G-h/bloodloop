from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """Allow only logged-in users whose role is in `roles`; everyone else gets 403."""
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(request, *a, **kw):
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *a, **kw)
        return wrapped
    return deco
