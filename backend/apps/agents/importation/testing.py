"""Fixtures of the import tests: reference data and workbooks built in memory."""

from datetime import date
from io import BytesIO

from openpyxl import Workbook

from apps.referentiels.models import (
    Categorie,
    Echelon,
    Fonction,
    Grade,
    Site,
    TypeContrat,
    UniteOrganisationnelle,
)

from .colonnes import FEUILLES

D2000 = date(2000, 1, 1)


def referentiels() -> None:
    """CDI and CDD, DRH and its service DRH-CAR, functions ATB and CB, grade AT2 with
    échelons 1 to 3, all open since 2000."""
    TypeContrat.objects.create(
        code="CDI",
        nom="Contrat à durée indéterminée",
        duree_determinee=False,
        periode_essai=True,
        date_ouverture=D2000,
    )
    TypeContrat.objects.create(
        code="CDD",
        nom="Contrat à durée déterminée",
        duree_determinee=True,
        periode_essai=True,
        date_ouverture=D2000,
    )
    site, _ = Site.objects.get_or_create(
        code="KIN", defaults={"nom": "Kinshasa", "ville": "Kinshasa", "siege": True}
    )
    drh = UniteOrganisationnelle.objects.create(
        code="DRH",
        nom="Direction des Ressources humaines",
        type="direction",
        site=site,
        date_ouverture=D2000,
    )
    UniteOrganisationnelle.objects.create(
        code="DRH-CAR",
        nom="Service Gestion de carrière",
        type="service",
        parent=drh,
        site=site,
        date_ouverture=D2000,
    )
    for code, nom in (("ATB", "Attaché de bureau"), ("CB", "Chef de bureau")):
        Fonction.objects.create(
            code=code, nom=nom, nature=Fonction.Nature.EXECUTION, date_ouverture=D2000
        )
    categorie = Categorie.objects.create(
        code="CC", nom="Collaboration", rang=2, date_ouverture=D2000
    )
    grade = Grade.objects.create(
        code="AT2", nom="Attaché de 2e classe", categorie=categorie, rang=1, date_ouverture=D2000
    )
    for numero in (1, 2, 3):
        Echelon.objects.create(grade=grade, numero=numero, date_ouverture=D2000)  # fmt: skip


def classeur(lignes: dict[str, list[list]] | None = None, *, sans=(), entetes=None) -> bytes:
    """A workbook with every sheet of the template and the given rows under the headers;
    `sans` leaves sheets out, `entetes` replaces a sheet's headers."""
    lignes = lignes or {}
    wb = Workbook()
    wb.remove(wb.active)
    for feuille in FEUILLES:
        if feuille.nom in sans:
            continue
        ws = wb.create_sheet(feuille.nom)
        ws.append((entetes or {}).get(feuille.nom, feuille.titres))
        for row in lignes.get(feuille.nom, []):
            ws.append(row)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
