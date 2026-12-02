from django.db import migrations
from django.db.models import F

# D048: the account already standing at the top of the structure gets the
# `company_head` role, as `set_company_head` gives it from now on.


def forwards(apps, schema_editor):
    head = apps.get_model("organization", "CompanyHead").objects.filter(pk=1).first()
    if head is None or head.user_id is None:
        return
    role = apps.get_model("access", "Role").objects.get(key="company_head", is_system=True)
    _, created = apps.get_model("access", "UserRole").objects.get_or_create(
        user_id=head.user_id, role=role
    )
    if created:
        # Anything issued for the old set of rights becomes stale (D020).
        apps.get_model("identity", "User").objects.filter(pk=head.user_id).update(
            permissions_version=F("permissions_version") + 1
        )


def backwards(apps, schema_editor):
    apps.get_model("access", "UserRole").objects.filter(role__key="company_head").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0002_company_head"),
        ("identity", "0006_user_deleted_at"),
        ("access", "0017_company_head_role"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
