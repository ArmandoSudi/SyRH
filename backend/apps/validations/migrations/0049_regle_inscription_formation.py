"""The approval rule of an enrolment in a training: its chef decides alone (training sessions D10)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="inscription_formation", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0048_inscription_formation")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
