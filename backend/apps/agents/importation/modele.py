"""The import template, generated from the reference data open today (data import D1 to D3)."""

from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from apps.referentiels.models import Echelon, Fonction, TypeContrat, UniteOrganisationnelle

from .colonnes import DATE, FEUILLES, SEXE, Feuille

ENTETE = Font(bold=True, color="FFFFFF")
FOND_ENTETE = PatternFill("solid", fgColor="3F4A2C")
EXEMPLE_POLICE = Font(italic=True, color="8C8C8C")
CODES = "Codes"
DATE_FORMAT = "DD/MM/YYYY"


def _feuille(ws, feuille: Feuille) -> None:
    ws.append(feuille.titres)
    ws.append([c.exemple for c in feuille.colonnes])
    for index, colonne in enumerate(feuille.colonnes, start=1):
        lettre = get_column_letter(index)
        entete = ws.cell(row=1, column=index)
        entete.font, entete.fill = ENTETE, FOND_ENTETE
        ws.cell(row=2, column=index).font = EXEMPLE_POLICE
        ws.column_dimensions[lettre].width = colonne.largeur
        if colonne.genre == DATE:
            ws.cell(row=2, column=index).number_format = DATE_FORMAT
        if colonne.genre == SEXE:
            choix = DataValidation(type="list", formula1='"M,F"', allow_blank=True)
            ws.add_data_validation(choix)
            choix.add(f"{lettre}2:{lettre}5001")
    ws.freeze_panes = "A2"


def _codes(ws, jour: date) -> None:
    """The open codes the sheets point to, side by side."""
    blocs = [
        ("Types de contrat", ["Code", "Nom"],
         [(t.code, t.nom) for t in TypeContrat.objects.ouvertes(jour).order_by("code")]),
        ("Unités", ["Code", "Nom", "Type"],
         [(u.code, u.nom, u.get_type_display())
          for u in UniteOrganisationnelle.objects.ouvertes(jour).order_by("code")]),
        ("Fonctions", ["Code", "Nom"],
         [(f.code, f.nom) for f in Fonction.objects.ouvertes(jour).order_by("code")]),
        ("Grades et échelons", ["Grade", "Nom", "Échelon"],
         [(e.grade.code, e.grade.nom, e.numero)
          for e in Echelon.objects.ouvertes(jour).select_related("grade")
          .order_by("grade__code", "numero")]),
    ]  # fmt: skip
    colonne = 1
    for titre, entetes, lignes in blocs:
        ws.cell(row=1, column=colonne, value=titre).font = Font(bold=True)
        for offset, entete in enumerate(entetes):
            cell = ws.cell(row=2, column=colonne + offset, value=entete)
            cell.font, cell.fill = ENTETE, FOND_ENTETE
            ws.column_dimensions[get_column_letter(colonne + offset)].width = (
                30 if entete == "Nom" else 12
            )
        for row, valeurs in enumerate(lignes, start=3):
            for offset, valeur in enumerate(valeurs):
                ws.cell(row=row, column=colonne + offset, value=valeur)
        colonne += len(entetes) + 1


def modele(jour: date) -> bytes:
    """The template as .xlsx bytes."""
    wb = Workbook()
    wb.remove(wb.active)
    for feuille in FEUILLES:
        _feuille(wb.create_sheet(feuille.nom), feuille)
    _codes(wb.create_sheet(CODES), jour)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
