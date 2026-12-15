"""The scale versions the fixed rules of 2026-12-14 give (pay scales D9): CNSS 5 % and union dues
2 % of the base salary, family allowances 20 USD per child and 30 USD for the wife, from
1 January 2015. Adds a missing version only; the CNSS employer share waits for Q41."""

from datetime import date
from decimal import Decimal

from django.db import migrations

EFFET = date(2015, 1, 1)


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    Bareme = apps.get_model("paie", "Bareme")
    versions = [
        ({"role": "cnss"}, {"taux": Decimal("5.00")}),
        ({"code": "SYN"}, {"taux": Decimal("2.00")}),
        (
            {"role": "allocations_familiales"},
            {"montant_enfant": Decimal("20.00"), "montant_epouse": Decimal("30.00")},
        ),
    ]
    for critere, valeurs in versions:
        rubrique = RubriquePaie.objects.filter(**critere, date_ouverture__lte=EFFET).first()
        if rubrique is None or Bareme.objects.filter(rubrique=rubrique).exists():
            continue
        Bareme.objects.bulk_create([Bareme(rubrique=rubrique, date_effet=EFFET, **valeurs)])


class Migration(migrations.Migration):
    dependencies = [("paie", "0003_baremes")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
