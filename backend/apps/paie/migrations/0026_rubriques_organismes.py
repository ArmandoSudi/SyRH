"""The bodies of the ARPTC's items, and the two employer's shares it had no item for (registers and
returns D8, D9). Neither has a rate: Rémunération enters it. None is created when its code is taken,
and an item that has a body keeps it."""

from datetime import date

from django.db import migrations

ORGANISMES = {"CNSS": "cnss", "CNSS-P": "cnss", "IPR": "dgi"}
RUBRIQUES = [
    ("INPP", "Cotisation INPP", "Vocational training levy (INPP)", "inpp", 20),
    ("ONEM", "Cotisation ONEM", "Employment office levy (ONEM)", "onem", 30),
]


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    for code, organisme in ORGANISMES.items():
        for rubrique in RubriquePaie.objects.filter(
            code=code, organisme="", nature__in=["retenue", "cotisation_patronale"]
        ):
            rubrique.organisme = organisme
            rubrique.save(update_fields=["organisme"])
    for code, libelle, libelle_en, organisme, ordre in RUBRIQUES:
        if RubriquePaie.objects.filter(code=code).exists():
            continue
        RubriquePaie.objects.create(
            code=code,
            libelle=libelle,
            libelle_en=libelle_en,
            nature="cotisation_patronale",
            mode_calcul="taux_base",
            base="salaire_base",
            organisme=organisme,
            ordre=ordre,
            date_ouverture=date(2015, 1, 1),
        )


class Migration(migrations.Migration):
    dependencies = [("paie", "0025_organisme")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
