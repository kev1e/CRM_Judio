from django.db import migrations
from django.db.models import F

# D053: a manager marks the days off of the people of the managed departments,
# the administrator — of anybody.
GRANTS = {
    "administrator": {"dayoff.manage": "company"},
    "department_manager": {"dayoff.manage": "managed_departments"},
}


def _bump(apps, roles):
    # Anything issued for the old set of rights becomes stale (D020).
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
    apps.get_model("access", "RoleGrant").objects.filter(
        role__in=roles, permission_code="dayoff.manage"
    ).delete()
    _bump(apps, roles)


class Migration(migrations.Migration):
    dependencies = [("access", "0019_days_off")]

    operations = [migrations.RunPython(forwards, backwards)]
