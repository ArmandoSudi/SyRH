"""The initial approval rules, from the Q20 MVP assumption (validation workflow D9)."""

from django.db import migrations

APPROUVEES = {"engagement", "promotion"}
TYPES = ["engagement", "renouvellement", "avancement", "promotion", "mutation"]


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for code in TYPES:
        RegleApprobation.objects.get_or_create(
            type_operation=code, defaults={"approbation_direction_rh": code in APPROUVEES}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0001_initial")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
