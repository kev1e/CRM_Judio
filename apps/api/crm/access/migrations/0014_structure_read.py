from django.db import migrations

# D044: every employee sees the company structure (a baseline right, held without
# a role). The administrator role lists every permission explicitly, so it gets
# the new one too; nobody's effective rights change by this row.
CODE = "structure.read"


def forwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    administrator = Role.objects.get(key="administrator", is_system=True)
    apps.get_model("access", "RoleGrant").objects.update_or_create(
        role=administrator, permission_code=CODE, defaults={"scope": "company"}
    )


def backwards(apps, schema_editor):
    apps.get_model("access", "RoleGrant").objects.filter(permission_code=CODE).delete()


class Migration(migrations.Migration):
    dependencies = [("access", "0013_administrator_full_access")]

    operations = [migrations.RunPython(forwards, backwards)]
