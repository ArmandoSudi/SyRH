"""The housing item gets its role, so that the engine finds it without its code (housing and
transport D4). Its scales stay. An item whose calculation Rémunération has changed is left as it
is."""

from django.db import migrations


def donner_le_role(apps, schema_editor):
    apps.get_model("paie", "RubriquePaie").objects.filter(
        code="LOG", mode_calcul="bareme_grade", role=""
    ).update(mode_calcul="calcule", role="logement")


def retirer_le_role(apps, schema_editor):
    apps.get_model("paie", "RubriquePaie").objects.filter(role="logement").update(
        mode_calcul="bareme_grade", role=""
    )


class Migration(migrations.Migration):
    dependencies = [("paie", "0008_role_logement")]

    operations = [migrations.RunPython(donner_le_role, retirer_le_role)]
