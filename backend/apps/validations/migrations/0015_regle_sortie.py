"""The approval rule of the exit, on: the directeur approves after the superior (exit D13)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="sortie", defaults={"approbation_direction_rh": True}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0014_sortie")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
