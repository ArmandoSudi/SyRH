"""The approval rule of a training plan: the Direction RH, once a year (training plan D5)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="plan_formation", defaults={"approbation_direction_rh": True}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0050_plan_formation")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
