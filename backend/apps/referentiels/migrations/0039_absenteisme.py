"""The absence types that count in the absenteeism rate at first (attendance report D6): sick
leave, absence autorisée and absence injustifiée. The reference editors change the list."""

from django.db import migrations
from django.db.models import Q


def cocher(apps, schema_editor):
    TypeAbsence = apps.get_model("referentiels", "TypeAbsence")
    for row in TypeAbsence.objects.filter(Q(nature="maladie") | Q(code__in=["AUT", "INJ"])):
        row.compte_absenteisme = True
        row.save(update_fields=["compte_absenteisme"])


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0038_compte_absenteisme")]

    operations = [migrations.RunPython(cocher, migrations.RunPython.noop)]
