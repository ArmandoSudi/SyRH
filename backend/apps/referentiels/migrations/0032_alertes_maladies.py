"""The sick and maternity leave alert types and the « repeated sick leave » parameter (maternity
and sickness D14 to D16). The recipient groups are linked after migrate
(apps.alertes.defauts)."""

from datetime import date

from django.db import migrations

TYPES = [
    ("LIMITE_MALADIE", "Limite de congé de maladie", [30]),
    ("RETOUR_MATERNITE", "Retour de congé de maternité", [15]),
    # The alert opens as soon as there are enough leaves, up to 366 days before its due date.
    ("MALADIES_REPETEES", "Congés de maladie répétés", [366]),
]


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    Parametre = apps.get_model("referentiels", "Parametre")
    for code, nom, delais in TYPES:
        TypeAlerte.objects.get_or_create(code=code, defaults={"nom": nom, "delais_jours": delais})
    if not Parametre.objects.filter(cle="maladies_repetees").exists():
        Parametre.objects.create(cle="maladies_repetees", valeur=3, date_ouverture=date(2015, 1, 1))


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0031_parametre_maladies")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
