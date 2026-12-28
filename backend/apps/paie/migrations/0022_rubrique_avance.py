"""The item of the instalments of an advance (advances and loans D2). Not created when its code or
its role is already taken."""

from datetime import date

from django.db import migrations
from django.db.models import Q


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    if RubriquePaie.objects.filter(Q(code="REM-AVA") | Q(role="avance")).exists():
        return
    RubriquePaie.objects.create(
        code="REM-AVA",
        libelle="Remboursement d'avance",
        libelle_en="Advance repayment",
        nature="retenue",
        mode_calcul="calcule",
        role="avance",
        ordre=45,
        date_ouverture=date(2015, 1, 1),
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0021_prets")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
