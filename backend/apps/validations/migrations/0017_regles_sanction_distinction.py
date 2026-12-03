"""The approval rules of sanctions (on) and distinctions (off): a sanction goes up to the
Direction RH, a distinction stops at the superior (sanctions and distinctions D12)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for type_operation, approbation in (("sanction", True), ("distinction", False)):
        RegleApprobation.objects.get_or_create(
            type_operation=type_operation, defaults={"approbation_direction_rh": approbation}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0016_types_sanction_distinction")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
