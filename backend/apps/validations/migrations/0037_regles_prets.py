"""The approval rules of the loans and of their changes: off, they stop at the author's superior
(advances and loans D1, D13)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for type_operation in ("pret", "changement_pret"):
        RegleApprobation.objects.get_or_create(
            type_operation=type_operation, defaults={"approbation_direction_rh": False}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0036_prets")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
