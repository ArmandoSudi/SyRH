"""8 hours in a day of pay, for the hourly rate, until the ARPTC confirms it (variable items D8,
Q52)."""

from datetime import date

from django.db import migrations


def creer(apps, schema_editor):
    Parametre = apps.get_model("referentiels", "Parametre")
    if not Parametre.objects.filter(cle="heures_jour_paie").exists():
        Parametre.objects.create(cle="heures_jour_paie", valeur=8, date_ouverture=date(2015, 1, 1))


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0044_parametre_heures_jour")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
