"""The approval rule of the final settlements: off, they stop at the author's superior (final
settlement D1). The Direction RH approves the exit before and the closing after."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="decompte_final", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0038_decompte_final")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
