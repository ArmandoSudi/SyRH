"""The « Fin de stage » alert type (interns D12). Its groups are linked after migrate
(apps.alertes.defauts)."""

from django.db import migrations


def creer(apps, schema_editor):
    apps.get_model("referentiels", "TypeAlerte").objects.get_or_create(
        code="FIN_STAGE", defaults={"nom": "Fin de stage", "delais_jours": [30, 7]}
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0041_types_stage")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
