"""The approval rule of opening leave balances: off, they stop at the author's superior
(annual leave D10)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="solde_conge", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0020_solde_conge")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
