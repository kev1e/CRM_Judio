from django.db import migrations
from django.db.models import F

# D062: «Продажи и долги». Department managers, whoever stands at the top of
# the company and the administrator see the dashboard.
GRANTS = {
    "administrator": {"sales.read": "company"},
    "company_head": {"sales.read": "company"},
    "department_manager": {"sales.read": "managed_departments"},
}
CODES = ["sales.read"]


def _bump(apps, roles):
    holders = apps.get_model("access", "UserRole").objects.filter(role__in=roles).values("user_id")
    apps.get_model("identity", "User").objects.filter(pk__in=holders).update(
        permissions_version=F("permissions_version") + 1
    )


def forwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    RoleGrant = apps.get_model("access", "RoleGrant")
    roles = []
    for key, grants in GRANTS.items():
        role = Role.objects.get(key=key, is_system=True)
        roles.append(role)
        for code, scope in grants.items():
            RoleGrant.objects.update_or_create(
                role=role, permission_code=code, defaults={"scope": scope}
            )
    _bump(apps, roles)


def backwards(apps, schema_editor):
    Role = apps.get_model("access", "Role")
    roles = list(Role.objects.filter(key__in=GRANTS, is_system=True))
    apps.get_model("access", "RoleGrant").objects.filter(permission_code__in=CODES).delete()
    _bump(apps, roles)


class Migration(migrations.Migration):
    dependencies = [("access", "0022_sheets")]

    operations = [migrations.RunPython(forwards, backwards)]
