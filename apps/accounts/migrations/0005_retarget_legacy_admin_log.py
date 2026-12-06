"""Retarget a pre-existing Django admin log foreign key to accounts.User."""

from django.db import migrations


def retarget_admin_log_user_fk(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "mysql":
        return

    table = "django_admin_log"
    if table not in connection.introspection.table_names():
        return

    User = apps.get_model("accounts", "User")
    user_id_type = User._meta.pk.db_type(connection).replace(" AUTO_INCREMENT", "")
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, table)
        legacy_fk = next(
            (
                name
                for name, details in constraints.items()
                if details.get("columns") == ["user_id"]
                and details.get("foreign_key") == ("auth_user", "id")
            ),
            None,
        )
        if not legacy_fk:
            return

        quote = connection.ops.quote_name
        cursor.execute(
            f"ALTER TABLE {quote(table)} "
            f"DROP FOREIGN KEY {quote(legacy_fk)}, "
            f"MODIFY COLUMN {quote('user_id')} {user_id_type} NOT NULL, "
            f"ADD CONSTRAINT {quote('bloodloop_adminlog_user_fk')} "
            f"FOREIGN KEY ({quote('user_id')}) "
            f"REFERENCES {quote('users')} ({quote('id')})"
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_import_legacy_superuser")]

    operations = [migrations.RunPython(retarget_admin_log_user_fk, migrations.RunPython.noop)]
