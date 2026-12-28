"""The care types Social starts with, all editable (care vouchers D11, Q68)."""

from django.db import migrations

TYPES = ("Consultation", "Hospitalisation", "Maternité", "Analyses", "Imagerie", "Médicaments",
         "Soins dentaires", "Optique")  # fmt: skip


def creer(apps, schema_editor):
    TypeSoin = apps.get_model("social", "TypeSoin")
    if not TypeSoin.objects.exists():
        TypeSoin.objects.bulk_create([TypeSoin(nom=nom) for nom in TYPES])


class Migration(migrations.Migration):
    dependencies = [("social", "0003_bons")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
