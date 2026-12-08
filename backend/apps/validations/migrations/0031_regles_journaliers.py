"""The approval rules of the day labourers' engagements, changes and statement: off, they stop at
the author's superior (day labourers D4, D5, D11)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for type_operation in ("journalier", "changement_journalier", "releve_journaliers"):
        RegleApprobation.objects.get_or_create(
            type_operation=type_operation, defaults={"approbation_direction_rh": False}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0030_journaliers")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
