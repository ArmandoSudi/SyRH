"""The contract alert types (career alerts D6, D7): end of a fixed-term contract, 90 and 30
days; end of probation, 30 and 15 days. Their recipient groups are linked after migrate
(apps.alertes.defauts)."""

from django.db import migrations

TYPES = (
    ("FIN_CONTRAT", "Fin de contrat", [90, 30]),
    ("FIN_PERIODE_ESSAI", "Fin de période d'essai", [30, 15]),
)


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    for code, nom, delais in TYPES:
        TypeAlerte.objects.get_or_create(code=code, defaults={"nom": nom, "delais_jours": delais})


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0018_type_alerte_enfant")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
