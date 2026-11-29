"""Reading a filled template into rows (data import D4, D10).

A structural problem (not an .xlsx, a missing sheet or column, too big) refuses the
whole file with FichierInvalide. A value that cannot be read is an error on its
cell, reported with the others by the import.
"""

import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .colonnes import CODE, DATE, ENTIER, EXEMPLE, FEUILLES, SEXE, Colonne, Feuille

TAILLE_MAX = 5 * 1024 * 1024
LIGNES_MAX = 5000

PAS_XLSX = "Le fichier n'est pas un classeur Excel (.xlsx) : utilisez le modèle fourni."
TROP_GROS = "Le fichier dépasse 5 Mo."
TROP_DE_LIGNES = "La feuille « {feuille} » dépasse {n} lignes."
FEUILLE_MANQUANTE = "La feuille « {feuille} » manque : utilisez le modèle fourni."
COLONNE_MANQUANTE = "La colonne « {colonne} » manque dans la feuille « {feuille} »."
OBLIGATOIRE = "Valeur obligatoire."
DATE_INVALIDE = "Date illisible : écrivez-la JJ/MM/AAAA."
SEXE_INVALIDE = "Sexe inconnu : M ou F."
ENTIER_INVALIDE = "Nombre entier attendu."

SEXES = {"M": "M", "MASCULIN": "M", "FILS": "M", "H": "M",
         "F": "F", "FEMININ": "F", "FÉMININ": "F", "FILLE": "F"}  # fmt: skip


class FichierInvalide(ValueError):
    """The file cannot be read as the template (D10)."""


@dataclass
class Ligne:
    feuille: str
    numero: int  # as Excel shows it
    valeurs: dict[str, object] = field(default_factory=dict)
    erreurs: dict[str, str] = field(default_factory=dict)  # column title -> message


def _entete(valeur) -> str:
    return " ".join(str(valeur or "").split()).casefold()


def _texte(valeur) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return " ".join(str(valeur).split())


def _date(valeur) -> date:
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    match = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", _texte(valeur))
    if not match:
        raise ValueError(DATE_INVALIDE)
    jour, mois, annee = (int(g) for g in match.groups())
    try:
        return date(annee, mois, jour)
    except ValueError:
        raise ValueError(DATE_INVALIDE) from None


def _valeur(colonne: Colonne, brute):
    texte = _texte(brute)
    if not texte:
        if colonne.obligatoire:
            raise ValueError(OBLIGATOIRE)
        return None if colonne.genre in (DATE, ENTIER) else ""
    if colonne.genre == DATE:
        return _date(brute)
    if colonne.genre == CODE:
        return texte.replace(" ", "").upper()
    if colonne.genre == SEXE:
        sexe = SEXES.get(texte.upper())
        if sexe is None:
            raise ValueError(SEXE_INVALIDE)
        return sexe
    if colonne.genre == ENTIER:
        try:
            nombre = float(texte.replace(",", "."))
        except ValueError:
            raise ValueError(ENTIER_INVALIDE) from None
        if not nombre.is_integer():
            raise ValueError(ENTIER_INVALIDE)
        return int(nombre)
    return texte


def _lire_feuille(ws, feuille: Feuille) -> list[Ligne]:
    rows = ws.iter_rows(values_only=True)
    entetes = [_entete(v) for v in next(rows, ())]
    positions = {}
    for colonne in feuille.colonnes:
        try:
            positions[colonne.cle] = entetes.index(_entete(colonne.titre))
        except ValueError:
            raise FichierInvalide(
                COLONNE_MANQUANTE.format(colonne=colonne.titre, feuille=feuille.nom)
            ) from None
    lignes = []
    for numero, row in enumerate(rows, start=2):
        brutes = {
            c.cle: (row[positions[c.cle]] if positions[c.cle] < len(row) else None)
            for c in feuille.colonnes
        }
        if all(_texte(v) == "" for v in brutes.values()):
            continue
        if _texte(brutes["matricule"]).upper() == EXEMPLE:
            continue
        if len(lignes) >= LIGNES_MAX:
            raise FichierInvalide(TROP_DE_LIGNES.format(feuille=feuille.nom, n=LIGNES_MAX))
        ligne = Ligne(feuille.nom, numero)
        for colonne in feuille.colonnes:
            try:
                ligne.valeurs[colonne.cle] = _valeur(colonne, brutes[colonne.cle])
            except ValueError as error:
                ligne.erreurs[colonne.titre] = str(error)
        lignes.append(ligne)
    return lignes


def lire(contenu: bytes) -> dict[str, list[Ligne]]:
    """The rows of each sheet, by sheet name, in file order (D4, D10)."""
    if len(contenu) > TAILLE_MAX:
        raise FichierInvalide(TROP_GROS)
    try:
        wb = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError):
        raise FichierInvalide(PAS_XLSX) from None
    try:
        noms = {_entete(nom): nom for nom in wb.sheetnames}
        resultat = {}
        for feuille in FEUILLES:
            nom = noms.get(_entete(feuille.nom))
            if nom is None:
                raise FichierInvalide(FEUILLE_MANQUANTE.format(feuille=feuille.nom))
            resultat[feuille.nom] = _lire_feuille(wb[nom], feuille)
        return resultat
    finally:
        wb.close()
