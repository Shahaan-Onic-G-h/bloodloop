from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from .models import Notification


def notify(user, title, message, url="", email=True):
    row = Notification.objects.create(recipient=user, title=title, message=message, url=url, is_demo=user.is_demo)
    if email and user.email:
        try:
            send_mail(f"BLOODLOOP: {title}", message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
            row.email_sent = True
            row.save(update_fields=["email_sent"])
        except Exception:
            pass
    return row


def notify_many(users, title, message, url=""):
    return [notify(user, title, message, url) for user in users.distinct()]


@transaction.atomic
def mark_read(user, notification_ids=None):
    rows = Notification.objects.select_for_update().filter(recipient=user, is_read=False)
    if notification_ids is not None:
        rows = rows.filter(pk__in=notification_ids)
    return rows.update(is_read=True)
