"""26 paid days in a full month, as on the current payslip (days of absence for pay D6)."""

from datetime import date

from django.db import migrations


def creer(apps, schema_editor):
    Parametre = apps.get_model("referentiels", "Parametre")
    if not Parametre.objects.filter(cle="jours_base_paie").exists():
        Parametre.objects.create(cle="jours_base_paie", valeur=26, date_ouverture=date(2015, 1, 1))


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0033_parametre_base_paie")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
