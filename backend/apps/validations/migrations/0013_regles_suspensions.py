"""The approval rules of the suspensions and the reprise, off (suspensions D11)."""

from django.db import migrations


def creer(apps, schema_editor):
    RegleApprobation = apps.get_model("validations", "RegleApprobation")
    for code in ("disponibilite", "detachement", "reprise"):
        RegleApprobation.objects.get_or_create(
            type_operation=code, defaults={"approbation_direction_rh": False}
        )


class Migration(migrations.Migration):
    dependencies = [("validations", "0012_suspensions")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
