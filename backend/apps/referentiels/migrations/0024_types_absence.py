"""The seven absence types of ADM-02 (absence types D8, D9), open from the day of the migration.

Each one's piece (certificat médical, ordre de mission) is linked when a document type with
that code is open that day; otherwise the reference editors set it on the Référentiels screen,
and the demo data links its own (create_demo_pieces)."""

from django.db import migrations
from django.db.models import Q
from django.utils import timezone

R, T, N = "remuneree", "transport_retenu", "non_remuneree"
TYPES = [
    # code, nom, effet, pièce, durée, unité, compte sur le congé
    ("CA", "Congé annuel", R, None, None, "", True),
    ("CC", "Congé de circonstance", R, None, None, "", False),
    ("MAL", "Maladie", T, "CMD", 6, "mois", False),
    ("MAT", "Maternité", T, "CMD", 3, "mois", False),
    ("MIS", "Mission", R, "ODM", None, "", False),
    ("AUT", "Absence autorisée", R, None, None, "", False),
    ("INJ", "Absence injustifiée", N, None, None, "", False),
]


def creer(apps, schema_editor):
    TypeAbsence = apps.get_model("referentiels", "TypeAbsence")
    TypeDocument = apps.get_model("referentiels", "TypeDocument")
    jour = timezone.localdate()
    ouverts = TypeDocument.objects.filter(date_ouverture__lte=jour).filter(
        Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=jour)
    )
    for code, nom, effet, piece, duree, unite, conge in TYPES:
        if TypeAbsence.objects.filter(code=code).exists():
            continue
        TypeAbsence.objects.create(
            code=code,
            nom=nom,
            effet_paie=effet,
            type_document=ouverts.filter(code=piece).first() if piece else None,
            duree_max=duree,
            unite_duree=unite,
            compte_conge=conge,
            avec_validation=True,
            date_ouverture=jour,
        )


class Migration(migrations.Migration):
    dependencies = [("referentiels", "0023_type_absence")]

    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
