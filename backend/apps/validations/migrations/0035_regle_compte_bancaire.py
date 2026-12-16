"""The approval rule of the bank accounts: off, they stop at the author's superior (bank transfer
D1)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="compte_bancaire", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0034_compte_bancaire")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
