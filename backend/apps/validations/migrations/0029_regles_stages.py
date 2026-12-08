"""The approval rules of internships and their changes: off, they stop at the author's superior
(interns D5, D6)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for type_operation in ("stage", "changement_stage"):
        RegleApprobation.objects.get_or_create(
            type_operation=type_operation, defaults={"approbation_direction_rh": False}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0028_stages")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
