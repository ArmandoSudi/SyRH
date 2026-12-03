"""The interim alert type (career alerts D10): the end of an interim, 30 and 7 days. Its
recipient groups are linked after migrate (apps.alertes.defauts)."""

from django.db import migrations


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    TypeAlerte.objects.get_or_create(
        code="FIN_INTERIM", defaults={"nom": "Fin d'intérim", "delais_jours": [30, 7]}
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0020_type_alerte_suspension")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
