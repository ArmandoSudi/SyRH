"""The first internship types (interns D3)."""

from datetime import date

from django.db import migrations

TYPES = [("ACA", "Stage académique"), ("PRO", "Stage professionnel")]


def creer(apps, schema_editor):
    TypeStage = apps.get_model("referentiels", "TypeStage")
    for code, nom in TYPES:
        if not TypeStage.objects.filter(code=code).exists():
            TypeStage.objects.create(code=code, nom=nom, date_ouverture=date(2015, 1, 1))


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0040_type_stage")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
