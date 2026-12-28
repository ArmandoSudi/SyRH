"""Reading the Excel files the users fill (tariff grid D15): the workbook, its limits, its header,
its cells. A structural problem refuses the file at once (FichierInvalide); the errors of the cells
are gathered and refuse it together (FichierErrone)."""

import re
import zipfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

TAILLE_MAX = 5 * 1024 * 1024
ERREURS_MAX = 200  # shown; all are counted

PAS_XLSX = "Le fichier n'est pas un classeur Excel (.xlsx) : utilisez le modèle fourni."
TROP_GROS = "Le fichier dépasse 5 Mo."
TROP_DE_LIGNES = "Le fichier dépasse {maximum} lignes."
FEUILLE_MANQUANTE = "La feuille « {feuille} » manque : utilisez le modèle fourni."
COLONNE_MANQUANTE = "La colonne « {colonne} » manque."
COLONNE_DOUBLE = "La colonne « {colonne} » est présente deux fois."


class FichierInvalide(ValueError):
    """The file cannot be read as the template."""


class FichierErrone(Exception):
    """The errors of the cells: ligne, colonne, message."""

    def __init__(self, erreurs: list[dict]):
        super().__init__(f"{len(erreurs)} erreurs")
        self.erreurs = erreurs

    def corps(self) -> dict:
        """What the API answers."""
        return {"nombre": len(self.erreurs), "erreurs": self.erreurs[:ERREURS_MAX]}


@contextmanager
def ouvrir(contenu: bytes):
    if len(contenu) > TAILLE_MAX:
        raise FichierInvalide(TROP_GROS)
    try:
        wb = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError):
        raise FichierInvalide(PAS_XLSX) from None
    try:
        yield wb
    finally:
        wb.close()


def texte(valeur) -> str:
    return "" if valeur is None else " ".join(str(valeur).split())


def decimal(valeur) -> Decimal | None:
    """A number, or its French writing; None for an empty cell. ValueError when it is neither."""
    if isinstance(valeur, bool):
        raise ValueError(valeur)
    ecrit = re.sub(r"\s", "", texte(valeur)).replace("−", "-").replace(",", ".")
    if not ecrit:
        return None
    try:
        lu = Decimal(ecrit)
    except InvalidOperation:
        raise ValueError(valeur) from None
    if not lu.is_finite():
        raise ValueError(valeur)
    return lu


def lignes_remplies(lignes: Iterable[tuple], colonnes: dict[int, object], maximum: int) -> Iterator:
    """The number and the cells of each row that is not empty, after the header."""
    nombre = 0
    for numero, ligne in enumerate(lignes, start=2):
        valeurs = {c: ligne[i] if i < len(ligne) else None for i, c in colonnes.items()}
        if any(texte(v) for v in valeurs.values()):
            nombre += 1
            if nombre > maximum:
                raise FichierInvalide(TROP_DE_LIGNES.format(maximum=maximum))
            yield numero, valeurs


# Writing the templates.


def ecrire_entete(ws, titres: list[tuple], largeur) -> None:
    """`titres`: the text and the background of each column; `largeur` gives a text's width."""
    for colonne, (titre, fond) in enumerate(titres, start=1):
        cellule = ws.cell(row=1, column=colonne, value=titre)
        cellule.font, cellule.fill = Font(bold=True, color="FFFFFF"), fond
        cellule.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(colonne)].width = largeur(titre)


def ecrire_texte(ws, ligne: int, colonne: int, valeur: str) -> None:
    """Never a formula, never a number: `0012` stays `0012`."""
    cellule = ws.cell(row=ligne, column=colonne, value=valeur)
    cellule.data_type, cellule.number_format = "s", "@"


def ecrire_ligne(ws, rang: int, valeurs: Iterable) -> None:
    """A row, each value in the format of its type."""
    for colonne, valeur in enumerate(valeurs, start=1):
        if isinstance(valeur, str):
            ecrire_texte(ws, rang, colonne, valeur)
        elif valeur is not None:
            cellule = ws.cell(row=rang, column=colonne, value=valeur)
            if isinstance(valeur, Decimal):
                cellule.number_format = "#,##0.00"
            elif isinstance(valeur, date):
                cellule.number_format = "dd/mm/yyyy"


def ecrire_aide(wb, titre: str, textes: Iterable[str]) -> None:
    aide = wb.create_sheet("Mode d'emploi")
    aide.column_dimensions["A"].width = 110
    for ligne in (titre, *textes):
        aide.append([ligne])
        aide.cell(row=aide.max_row, column=1).alignment = Alignment(wrap_text=True)
    aide["A1"].font = Font(bold=True, size=13)
