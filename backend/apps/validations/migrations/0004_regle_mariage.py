"""The approval rule for a wife's Mariage: no approval by the Direction RH (wife D8)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="mariage", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0003_suivre_operations")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
