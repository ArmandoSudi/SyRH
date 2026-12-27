"""The approval rule of an emergency's care voucher: the superior's validation is enough, until the
Direction RH decides otherwise (care vouchers D15)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="bon_urgence", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0042_bon_urgence")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
