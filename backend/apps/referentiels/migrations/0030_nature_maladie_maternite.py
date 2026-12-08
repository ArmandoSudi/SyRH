"""The seeded « Maladie » and « Maternité » types take their nature (maternity and sickness D2).

Every MAL and MAT type, open or closed, used or not: the nature says what they already are. A
type without a maximum duration, or counting against annual leave, stays « Ordinaire » for the
reference editors to correct."""

from django.db import migrations

NATURES = {"MAL": "maladie", "MAT": "maternite"}


def marquer(apps, schema_editor):
    TypeAbsence = apps.get_model("referentiels", "TypeAbsence")
    for row in TypeAbsence.objects.filter(code__in=NATURES, nature="ordinaire",
                                          duree_max__isnull=False, compte_conge=False):  # fmt: skip
        row.nature = NATURES[row.code]
        row.save(update_fields=["nature"])


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0029_nature_absence")]

    operations = [migrations.RunPython(marquer, migrations.RunPython.noop)]
