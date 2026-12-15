"""The approval rule of the pay closing: on, the Direction RH approves it after the author's
superior (pay period D5)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="cloture_paie", defaults={"approbation_direction_rh": True}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0032_cloture_paie")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
