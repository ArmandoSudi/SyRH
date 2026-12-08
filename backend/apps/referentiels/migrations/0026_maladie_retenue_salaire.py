"""« Maladie » becomes « Retenue sur salaire » (absences D18, Q8 answer of 26 November 2026).

Only the open MAL type, only while it still reads « Transport non versé » as seeded and no
absence uses it: a type an editor changed, or one absences already follow, is left alone."""

from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def corriger(apps, schema_editor):
    TypeAbsence = apps.get_model("referentiels", "TypeAbsence")
    Absence = apps.get_model("agents", "Absence")
    jour = timezone.localdate()
    ouverts = TypeAbsence.objects.filter(code="MAL", date_ouverture__lte=jour).filter(
        Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=jour)
    )
    for row in ouverts.filter(effet_paie="transport_retenu"):
        if not Absence.objects.filter(type=row).exists():
            row.effet_paie = "retenue_salaire"
            row.save(update_fields=["effet_paie"])


class Migration(migrations.Migration):
    dependencies = [
        ("referentiels", "0025_evenement_absence"),
        ("agents", "0022_absence"),
    ]

    operations = [migrations.RunPython(corriger, migrations.RunPython.noop)]
