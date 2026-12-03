"""The first alert type, a child reaching the age limit (alert engine D7): 90 and 30 days,
read by Administration du personnel, its chef de service and the Direction RH. The groups
are created here when missing; sync_groups() gives them their rights after migrate."""

from django.db import migrations

GROUPES = (
    "Administration du personnel",
    "Chef de service — Administration du personnel",
    "Direction RH",
)


def creer(apps, schema_editor):
    TypeAlerte = apps.get_model("referentiels", "TypeAlerte")
    Group = apps.get_model("auth", "Group")
    type_, created = TypeAlerte.objects.get_or_create(
        code="ENFANT_LIMITE_AGE",
        defaults={"nom": "Enfant atteignant la limite d'âge", "delais_jours": [90, 30]},
    )
    if created:
        type_.groupes.set([Group.objects.get_or_create(name=name)[0] for name in GROUPES])


class Migration(migrations.Migration):
    dependencies = [
        ("referentiels", "0017_type_alerte"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
