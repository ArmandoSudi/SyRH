"""The approval rule for the end of a dependant's status: no approval by the Direction RH
(end of dependant status D7)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="fin_dependance", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0007_type_naissance")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
