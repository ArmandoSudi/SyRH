"""The item of the deductions decided by a sanction (variable items D19). Not created when its code
or its role is already taken."""

from datetime import date

from django.db import migrations
from django.db.models import Q


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    if RubriquePaie.objects.filter(Q(code="DEC") | Q(role="decision")).exists():
        return
    RubriquePaie.objects.create(
        code="DEC",
        libelle="Retenue sur décision",
        libelle_en="Deduction by decision",
        nature="retenue",
        mode_calcul="calcule",
        role="decision",
        ordre=35,
        date_ouverture=date(2015, 1, 1),
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0011_role_decision")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
