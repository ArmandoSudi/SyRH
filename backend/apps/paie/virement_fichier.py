"""The Excel file of a bank (bank transfer D18, D19, specs/2026-12-16-bank-transfer): a header row,
then a row per agent. No title and no total, since the bank reads the rows."""

import io
from collections.abc import Iterable

from openpyxl import Workbook
from openpyxl.styles import Font

from .models import LigneVirement, OrdreVirement

COLONNES = (("Nom", 44), ("Numéro de compte", 36), ("Montant (USD)", 18))


def nom_fichier(ordre: OrdreVirement, banque_code: str) -> str:
    """« virement-BCF-2026-11.xlsx », then « virement-BCF-2026-11-ordre-2.xlsx »."""
    suite = f"-ordre-{ordre.numero}" if ordre.numero > 1 else ""
    return f"virement-{banque_code}-{ordre.cloture.periode.mois:%Y-%m}{suite}.xlsx"


def classeur(lignes: Iterable[LigneVirement]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Virement"
    ws.append([titre for titre, _ in COLONNES])
    for cell, (_, largeur) in zip(ws[1], COLONNES, strict=True):
        cell.font = Font(bold=True)
        ws.column_dimensions[cell.column_letter].width = largeur
    for ligne in lignes:
        ws.append([ligne.nom, ligne.numero_compte, ligne.montant])
        nom, numero, montant = ws[ws.max_row]
        nom.data_type = numero.data_type = "s"  # never a formula
        numero.number_format = "@"  # text: Excel keeps the zeros when it is edited
        montant.number_format = "#,##0.00"
    ws.freeze_panes = "A2"
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
