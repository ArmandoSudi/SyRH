"""The suspension alert type (career alerts D9): the planned end of a mise en disponibilité or
a détachement, 30 and 15 days. Its recipient groups are linked after migrate
(apps.alertes.defauts)."""

from django.db import migrations


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    TypeAlerte.objects.get_or_create(
        code="FIN_SUSPENSION", defaults={"nom": "Fin de suspension", "delais_jours": [30, 15]}
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0019_types_alerte_contrat")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
