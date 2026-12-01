"""The approval rule of Intérim, off: the superior's validation is enough (interims D8)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="interim", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0010_interim")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
