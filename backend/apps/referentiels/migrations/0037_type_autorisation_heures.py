"""The document type of signed overtime authorisations (overtime D9)."""

from datetime import date

from django.db import migrations


def creer(apps, schema_editor):
    TypeDocument = apps.get_model("referentiels", "TypeDocument")
    if not TypeDocument.objects.filter(code="AHS").exists():
        TypeDocument.objects.create(
            code="AHS",
            nom="Autorisation d'heures supplémentaires",
            date_ouverture=date(2015, 1, 1),
        )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0036_parametres_nuit")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
