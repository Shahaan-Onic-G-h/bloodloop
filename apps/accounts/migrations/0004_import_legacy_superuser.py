"""Preserve the old built-in Django superuser when enabling BLOODLOOP roles."""

from datetime import timezone as datetime_timezone

from django.db import migrations
from django.utils import timezone


def import_legacy_superusers(apps, schema_editor):
    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    if "auth_user" not in tables:
        return

    User = apps.get_model("accounts", "User")
    db_alias = connection.alias
    quote = connection.ops.quote_name

    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT id, password, last_login, is_superuser, username, "
            f"first_name, last_name, email, is_staff, is_active, date_joined "
            f"FROM {quote('auth_user')} WHERE is_superuser = %s",
            [True],
        )
        rows = cursor.fetchall()

    for row in rows:
        (
            user_id,
            password,
            last_login,
            is_superuser,
            username,
            first_name,
            last_name,
            email,
            is_staff,
            is_active,
            date_joined,
        ) = row
        if User.objects.using(db_alias).filter(pk=user_id).exists():
            continue
        if last_login and timezone.is_naive(last_login):
            last_login = timezone.make_aware(last_login, datetime_timezone.utc)
        if timezone.is_naive(date_joined):
            date_joined = timezone.make_aware(date_joined, datetime_timezone.utc)
        User.objects.using(db_alias).create(
            id=user_id,
            password=password,
            last_login=last_login,
            is_superuser=is_superuser,
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            is_staff=is_staff,
            is_active=is_active,
            date_joined=date_joined,
            role="admin",
            phone="",
            is_verified=True,
            is_demo=False,
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_user_is_demo")]

    operations = [
        migrations.RunPython(import_legacy_superusers, migrations.RunPython.noop),
    ]
