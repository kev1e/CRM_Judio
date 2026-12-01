from django.db import migrations
from django.db.models import F

# D045: bonuses. Managers read and give them in the departments they manage, the
# administrator everywhere. (Every employee reads their own without a role.)
GRANTS = {
    "administrator": {"bonus.read": "company", "bonus.award": "company"},
    "department_manager": {
        "bonus.read": "managed_departments",
        "bonus.award": "managed_departments",
    },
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
        role__in=roles, permission_code__in=["bonus.read", "bonus.award"]
    ).delete()
    _bump(apps, roles)


class Migration(migrations.Migration):
    dependencies = [("access", "0014_structure_read")]

    operations = [migrations.RunPython(forwards, backwards)]
