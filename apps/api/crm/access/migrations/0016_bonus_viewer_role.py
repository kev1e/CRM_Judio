from django.db import migrations

# D046: the built-in role "reads the bonuses of every department".


def forwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    role, _ = Role.objects.get_or_create(
        key="bonus_viewer",
        defaults={
            "name": "Видит премии всех отделов",
            "description": (
                "Руководитель, которому администратор открыл премии сотрудников "
                "всех отделов. Только просмотр."
            ),
            "is_system": True,
        },
    )
    apps.get_model("access", "RoleGrant").objects.get_or_create(
        role=role, permission_code="bonus.read", defaults={"scope": "company"}
    )


def backwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    apps.get_model("access", "UserRole").objects.filter(role__key="bonus_viewer").delete()
    apps.get_model("access", "RoleGrant").objects.filter(role__key="bonus_viewer").delete()
    Role.objects.filter(key="bonus_viewer", is_system=True).delete()


class Migration(migrations.Migration):
    dependencies = [("access", "0015_bonuses")]

    operations = [migrations.RunPython(forwards, backwards)]
