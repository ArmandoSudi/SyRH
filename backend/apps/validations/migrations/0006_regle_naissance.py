"""The approval rule for a child's Naissance: no approval by the Direction RH (children D9)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="naissance", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0005_type_mariage")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
