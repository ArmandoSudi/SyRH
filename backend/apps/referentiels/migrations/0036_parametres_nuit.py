"""The night for overtime, 19 h to 5 h until the ARPTC confirms it (overtime D4)."""

from datetime import date

from django.db import migrations


def creer(apps, schema_editor):
    Parametre = apps.get_model("referentiels", "Parametre")
    for cle, valeur in (("nuit_debut", 19), ("nuit_fin", 5)):
        if not Parametre.objects.filter(cle=cle).exists():
            Parametre.objects.create(cle=cle, valeur=valeur, date_ouverture=date(2015, 1, 1))


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0035_majorations_heures")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
