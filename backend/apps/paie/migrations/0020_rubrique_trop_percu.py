"""The item of what an agent owes after an adjustment and the net pay could not bear (retroactive
adjustments D11). Not created when its code or its role is already taken."""

from datetime import date

from django.db import migrations
from django.db.models import Q


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    if RubriquePaie.objects.filter(Q(code="TRP") | Q(role="trop_percu")).exists():
        return
    RubriquePaie.objects.create(
        code="TRP",
        libelle="Trop-perçu",
        libelle_en="Overpayment",
        nature="retenue",
        mode_calcul="calcule",
        role="trop_percu",
        ordre=90,
        date_ouverture=date(2015, 1, 1),
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0019_rappels")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
