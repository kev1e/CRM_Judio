from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("projects", "0004_fill_departments")]

    # The column's content was copied into `projects_department` by 0004.
    operations = [migrations.RemoveField(model_name="project", name="owning_department")]
