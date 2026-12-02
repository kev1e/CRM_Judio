from django.db import migrations
from django.db.models import F

# D050: the head of the company creates tasks for any department. (That every
# employee may set a task to anybody is a baseline right and needs no row.)


def _bump(apps, role):
    holders = apps.get_model("access", "UserRole").objects.filter(role=role).values("user_id")
    apps.get_model("identity", "User").objects.filter(pk__in=holders).update(
        permissions_version=F("permissions_version") + 1
    )


def forwards(apps, schema_editor):
    role = apps.get_model("access", "Role").objects.get(key="company_head", is_system=True)
    apps.get_model("access", "RoleGrant").objects.update_or_create(
        role=role, permission_code="task.create", defaults={"scope": "company"}
    )
    _bump(apps, role)


def backwards(apps, schema_editor):
    role = apps.get_model("access", "Role").objects.get(key="company_head", is_system=True)
    apps.get_model("access", "RoleGrant").objects.filter(
        role=role, permission_code="task.create"
    ).delete()
    _bump(apps, role)


class Migration(migrations.Migration):
    dependencies = [
        ("access", "0017_company_head_role"),
        ("identity", "0007_profile"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
