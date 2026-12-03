from django.db import migrations

# D056: a project no longer has a main department. Its former owning department
# and every department somebody takes part from become the project's departments.


def forwards(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectMember = apps.get_model("projects", "ProjectMember")
    ProjectDepartment = apps.get_model("projects", "ProjectDepartment")
    pairs = set(Project.objects.values_list("pk", "owning_department_id"))
    pairs |= set(ProjectMember.objects.values_list("project_id", "participation_department_id"))
    ProjectDepartment.objects.bulk_create(
        [
            ProjectDepartment(project_id=project_id, department_id=department_id)
            for project_id, department_id in sorted(pairs, key=str)
        ],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):
    dependencies = [("projects", "0003_departments")]

    # Going back would need a main department that no longer exists.
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
