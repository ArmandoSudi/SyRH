"""The DRC's legal holidays and the two annual leave parameters (annual leave D2, D5, D6).

The holidays come back every year, open from 01/01/2015 like the rest of the reference data,
so leave balances of past years count them; Simon Kimbangu (6 April) and the Génocide
congolais (2 August) open from 01/01/2023, when they became holidays. The ARPTC checks the
list and the reference editors correct it. The parameters follow the labour code: one working
day per month of service, one day more per five years of seniority."""

from datetime import date

from django.db import migrations

OUVERTURE = date(2015, 1, 1)
DEPUIS_2023 = date(2023, 1, 1)
FERIES = [
    # jour, mois, nom[, ouverture]
    (1, 1, "Nouvel an"),
    (4, 1, "Martyrs de l'indépendance"),
    (16, 1, "Laurent-Désiré Kabila"),
    (17, 1, "Patrice-Émery Lumumba"),
    (6, 4, "Simon Kimbangu", DEPUIS_2023),
    (1, 5, "Fête du travail"),
    (17, 5, "Révolution et Libération"),
    (30, 6, "Indépendance"),
    (1, 8, "Fête des parents"),
    (2, 8, "Génocide congolais", DEPUIS_2023),
    (25, 12, "Noël"),
]
PARAMETRES = [("jours_conge_mois", 1), ("anciennete_conge", 5)]


def creer(apps, schema_editor):
    JourFerie = apps.get_model("referentiels", "JourFerie")
    Parametre = apps.get_model("referentiels", "Parametre")
    for jour, mois, nom, *ouverture in FERIES:
        if not JourFerie.objects.filter(jour=jour, mois=mois).exists():
            JourFerie.objects.create(jour=jour, mois=mois, nom=nom,
                                     date_ouverture=ouverture[0] if ouverture else OUVERTURE)  # fmt: skip
    for cle, valeur in PARAMETRES:
        if not Parametre.objects.filter(cle=cle).exists():
            Parametre.objects.create(cle=cle, valeur=valeur, date_ouverture=OUVERTURE)


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0027_jour_ferie_conge")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
