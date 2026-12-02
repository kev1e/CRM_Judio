from django.db import migrations

# D048: the built-in role of the person at the top of the company structure:
# reading everything the departments have, company-wide. The administrator role
# lists every permission explicitly, so it gets the new `project.read` too.
GRANTS = ("task.read", "user.read", "department.read", "project.read", "bonus.read")


def forwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    RoleGrant = apps.get_model("access", "RoleGrant")
    role, _ = Role.objects.get_or_create(
        key="company_head",
        defaults={
            "name": "Руководитель компании",
            "description": (
                "Тот, кто стоит наверху структуры компании. Видит задачи, сотрудников, "
                "отделы, проекты и премии всех отделов. Только просмотр."
            ),
            "is_system": True,
        },
    )
    for code in GRANTS:
        RoleGrant.objects.get_or_create(
            role=role, permission_code=code, defaults={"scope": "company"}
        )
    administrator = Role.objects.get(key="administrator", is_system=True)
    RoleGrant.objects.update_or_create(
        role=administrator, permission_code="project.read", defaults={"scope": "company"}
    )


def backwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    apps.get_model("access", "UserRole").objects.filter(role__key="company_head").delete()
    apps.get_model("access", "RoleGrant").objects.filter(role__key="company_head").delete()
    apps.get_model("access", "RoleGrant").objects.filter(permission_code="project.read").delete()
    Role.objects.filter(key="company_head", is_system=True).delete()


class Migration(migrations.Migration):
    dependencies = [("access", "0016_bonus_viewer_role")]

    operations = [migrations.RunPython(forwards, backwards)]
