"""The approval rule of absence statements: off, they stop at the author's superior (days of
absence for pay D8)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    RegleApprobation.objects.get_or_create(
        type_operation="releve_absences", defaults={"approbation_direction_rh": False}
    )


class Migration(migrations.Migration):
    dependencies = [("validations", "0023_releve_absences")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
