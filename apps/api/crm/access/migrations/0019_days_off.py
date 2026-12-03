from django.db import migrations
from django.db.models import F

# D052: the table of days off. Every employee reads their departments and
# projects without a role; the administrator and whoever stands at the top of
# the company read everybody.
ROLES = ("administrator", "company_head")


def _bump(apps, roles):
    holders = apps.get_model("access", "UserRole").objects.filter(role__in=roles).values("user_id")
    apps.get_model("identity", "User").objects.filter(pk__in=holders).update(
        permissions_version=F("permissions_version") + 1
    )


def forwards(apps, schema_editor):
    roles = list(apps.get_model("access", "Role").objects.filter(key__in=ROLES, is_system=True))
    for role in roles:
        apps.get_model("access", "RoleGrant").objects.update_or_create(
            role=role, permission_code="dayoff.read", defaults={"scope": "company"}
        )
    _bump(apps, roles)


def backwards(apps, schema_editor):
    roles = list(apps.get_model("access", "Role").objects.filter(key__in=ROLES, is_system=True))
    apps.get_model("access", "RoleGrant").objects.filter(permission_code="dayoff.read").delete()
    _bump(apps, roles)


class Migration(migrations.Migration):
    dependencies = [("access", "0018_tasks_to_anybody")]

    operations = [migrations.RunPython(forwards, backwards)]
