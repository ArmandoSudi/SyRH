"""The retirement alert type (career alerts D8, CAR-14): the forecast last day in service, 12,
6 and 3 months ahead as 365, 180 and 90 days. Its recipient groups are linked after migrate
(apps.alertes.defauts)."""

from django.db import migrations


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    TypeAlerte.objects.get_or_create(
        code="RETRAITE", defaults={"nom": "Départ à la retraite", "delais_jours": [365, 180, 90]}
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0021_type_alerte_interim")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
