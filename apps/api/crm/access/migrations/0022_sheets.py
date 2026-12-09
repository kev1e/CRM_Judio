from django.db import migrations
from django.db.models import F

# D060: the «Таблицы» section. Department managers, whoever stands at the top
# of the company and the administrator read it and add tables to it.
GRANTS = {
    "administrator": {"sheet.read": "company", "sheet.manage": "company"},
    "company_head": {"sheet.read": "company", "sheet.manage": "company"},
    "department_manager": {
        "sheet.read": "managed_departments",
        "sheet.manage": "managed_departments",
    },
}
CODES = ["sheet.read", "sheet.manage"]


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
    dependencies = [("access", "0021_department_members")]

    operations = [migrations.RunPython(forwards, backwards)]
