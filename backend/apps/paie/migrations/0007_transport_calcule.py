"""The transport item gets its role, so that the engine finds it without its code (base salary
D10). Its scales stay. An item whose calculation Rémunération has changed is left as it is."""

from django.db import migrations


def donner_le_role(apps, schema_editor):
    apps.get_model("paie", "RubriquePaie").objects.filter(
        code="TRA", mode_calcul="bareme_grade", role=""
    ).update(mode_calcul="calcule", role="transport")


def retirer_le_role(apps, schema_editor):
    apps.get_model("paie", "RubriquePaie").objects.filter(role="transport").update(
        mode_calcul="bareme_grade", role=""
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0006_calcul_transport")]

    operations = [migrations.RunPython(donner_le_role, retirer_le_role)]
