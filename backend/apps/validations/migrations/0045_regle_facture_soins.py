"""The approval rule of a provider's invoice: the chef's validation is enough by itself, and
factures.raison_approbation() asks for the Direction RH case by case (dispute statement D5)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="facture_soins", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0044_facture_soins")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
