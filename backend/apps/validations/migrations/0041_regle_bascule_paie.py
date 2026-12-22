"""The approval rule of the switch to SyRH's pay: the Direction RH approves it (parallel run D18)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="bascule_paie", defaults={"approbation_direction_rh": True}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0040_bascule_paie")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
