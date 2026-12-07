"""The approval rule of overtime: off, it stops at the author's superior unless the agent passes
the monthly ceiling (overtime D10, D11)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="heures_sup", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0025_heures_sup")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
