"""The items of a final settlement (final settlement D4, D9): the leave not taken, computed, and two
indemnities typed as amounts. None is created when its code or its role is already taken."""

from datetime import date

from django.db import migrations

RUBRIQUES = [
    ("IND-CGE", "Indemnité de congé non pris", "Unused leave allowance", "calcule", "conge", 70),
    ("IND-PRE", "Indemnité de préavis", "Notice allowance", "montant_saisi", "", 80),
    ("IND-FIN", "Indemnité de fin de service", "End of service allowance", "montant_saisi", "", 90),
]


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    for code, libelle, libelle_en, mode, role, ordre in RUBRIQUES:
        pris = RubriquePaie.objects.filter(code=code).exists()
        if pris or (role and RubriquePaie.objects.filter(role=role).exists()):
            continue
        RubriquePaie.objects.create(
            code=code,
            libelle=libelle,
            libelle_en=libelle_en,
            nature="gain",
            mode_calcul=mode,
            role=role,
            ordre=ordre,
            date_ouverture=date(2015, 1, 1),
        )


class Migration(migrations.Migration):
    dependencies = [("paie", "0023_decompte_final")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
