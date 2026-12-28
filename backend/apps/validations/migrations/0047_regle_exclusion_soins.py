"""The approval rule of an exclusion from medical cover: the Direction RH approves it, since it
withdraws a right (exclusions D3)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="exclusion_soins", defaults={"approbation_direction_rh": True}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0046_exclusion_soins")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
