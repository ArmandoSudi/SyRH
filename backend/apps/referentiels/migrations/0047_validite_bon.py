"""A care voucher is valid 30 days until the ARPTC confirms it (care vouchers D12, Q68)."""

from datetime import date

from django.db import migrations


def creer(apps, schema_editor):
    Parametre = apps.get_model("referentiels", "Parametre")
    if not Parametre.objects.filter(cle="validite_bon").exists():
        Parametre.objects.create(cle="validite_bon", valeur=30, date_ouverture=date(2015, 1, 1))


def retirer(apps, schema_editor):
    """Its key is unknown to the constraints of the migration before."""
    apps.get_model("referentiels", "Parametre").objects.filter(cle="validite_bon").delete()


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0046_parametre_validite_bon")]

    operations = [migrations.RunPython(creer, retirer)]
