"""The approval rule of absences: off, they stop at the author's superior (absences D9)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="absence", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0018_type_absence")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
