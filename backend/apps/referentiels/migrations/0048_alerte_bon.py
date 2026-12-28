"""The « Bon de soins bientôt expiré » alert type (voucher lifecycle D11). Its groups are linked
after migrate (apps.alertes.defauts)."""

from django.db import migrations


def creer(apps, schema_editor):
    apps.get_model("referentiels", "TypeAlerte").objects.get_or_create(
        code="BON_EXPIRE",
        defaults={"nom": "Bon de soins bientôt expiré", "delais_jours": [3]},
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0047_validite_bon")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
