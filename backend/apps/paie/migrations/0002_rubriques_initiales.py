"""The ARPTC's pay items, from the payslip model and the fixed rules of 2026-12-14 (pay items
D9). Creates a missing code only and never changes an existing row."""

from datetime import date

from django.db import migrations

OUVERTURE = date(2015, 1, 1)

# code, libellé, libellé anglais, nature, mode, rôle, base, imposable/cotisable, ordre
RUBRIQUES = [
    ("SAL-BASE", "Salaire de base", "Basic salary", "gain", "calcule", "salaire_base", "", True, 10),
    ("ANC", "Prime d'ancienneté", "Seniority bonus", "gain", "calcule", "anciennete", "", False, 20),
    ("INT", "Prime d'intérim", "Acting allowance", "gain", "calcule", "interim", "", False, 30),
    ("HS", "Heures supplémentaires", "Overtime", "gain", "calcule", "heures_sup", "", False, 40),
    (
        "ALF",
        "Allocations familiales",
        "Family allowances",
        "gain",
        "calcule",
        "allocations_familiales",
        "",
        False,
        50,
    ),
    ("SCO", "Prime de scolarité", "School bonus", "gain", "calcule", "prime_scolarite", "", False, 60),
    ("LOG", "Logement", "Housing", "avantage_legal", "bareme_grade", "", "", False, 10),
    ("TRA", "Transport", "Transport", "avantage_legal", "bareme_grade", "", "", False, 20),
    ("ABS", "Retenue pour absence", "Absence deduction", "retenue", "calcule", "absence", "", False, 5),
    ("CNSS", "Cotisation CNSS", "Social security (CNSS)", "retenue", "calcule", "cnss", "", False, 10),
    (
        "IPR",
        "Impôt professionnel sur les rémunérations",
        "Income tax (IPR)",
        "retenue",
        "calcule",
        "ipr",
        "",
        False,
        20,
    ),
    ("SYN", "Cotisation syndicale", "Union dues", "retenue", "taux_base", "", "salaire_base", False, 30),
    ("PRET", "Remboursement de prêt", "Loan repayment", "retenue", "calcule", "pret", "", False, 40),
    (
        "PRET-BQ",
        "Retenue pour prêt bancaire",
        "Bank loan deduction",
        "retenue",
        "calcule",
        "pret_bancaire",
        "",
        False,
        50,
    ),
    ("AVA", "Avance sur salaire", "Salary advance", "retenue", "montant_saisi", "", "", False, 60),
    (
        "CNSS-P",
        "CNSS, part patronale",
        "Social security, employer share",
        "cotisation_patronale",
        "taux_base",
        "",
        "salaire_base",
        False,
        10,
    ),
]


def creer(apps, schema_editor):
    RubriquePaie = apps.get_model("paie", "RubriquePaie")
    existants = set(RubriquePaie.objects.values_list("code", flat=True))
    RubriquePaie.objects.bulk_create(
        RubriquePaie(
            code=code,
            libelle=libelle,
            libelle_en=libelle_en,
            nature=nature,
            mode_calcul=mode,
            role=role,
            base=base,
            imposable=assiette,
            cotisable=assiette,
            ordre=ordre,
            date_ouverture=OUVERTURE,
        )
        for code, libelle, libelle_en, nature, mode, role, base, assiette, ordre in RUBRIQUES
        if code not in existants
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0001_initial")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
