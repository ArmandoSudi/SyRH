"""The first alert type, a child reaching the age limit (alert engine D7): 90 and 30 days.
Its recipient groups (Administration du personnel, its chef de service and the Direction RH)
are linked after migrate, once sync_groups() has created them: see apps.alertes.defauts."""

from django.db import migrations


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    TypeAlerte.objects.get_or_create(
        code="ENFANT_LIMITE_AGE",
        defaults={"nom": "Enfant atteignant la limite d'âge", "delais_jours": [90, 30]},
    )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0017_type_alerte")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
