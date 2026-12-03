import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models

import crm.common.ids


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0003_company_head_role"),
        ("projects", "0002_zones"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProjectDepartment",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=crm.common.ids.new_id,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                ),
                (
                    "department",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="project_links",
                        to="organization.department",
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="departments",
                        to="projects.project",
                    ),
                ),
            ],
            options={
                "db_table": "projects_department",
                "ordering": ["created_at", "id"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("project", "department"), name="projects_department_unique"
                    )
                ],
            },
        ),
    ]
