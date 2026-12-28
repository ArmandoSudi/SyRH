"""The Excel file of an invoice (invoice entry D6): SyRH's template and its reading, whole or
refused with every error. It takes what the provider wrote, right or wrong (D4)."""

import re
from collections.abc import Iterable
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from openpyxl import Workbook

from apps.core.classeurs import (
    FEUILLE_MANQUANTE,
    FichierErrone,
    FichierInvalide,
    decimal,
    ecrire_aide,
    ecrire_entete,
    ecrire_texte,
    lignes_remplies,
    ouvrir,
    texte,
)

from .models import (
    ACTE_OBLIGATOIRE,
    MONTANT_POSITIF,
    PATIENT_OBLIGATOIRE,
    QUANTITE_POSITIVE,
    LigneFacture,
    Prestataire,
    numero_de_bon,
)
from .tarifs_fichier import FOND, POUSSIERE, TROP_LONG, lire_colonnes

LIGNES_MAX = 10_000
BON, PATIENT, JOUR = "Numéro du bon", "Patient", "Date des soins"
CODE, ACTE = "Code de l'acte", "Acte"
QUANTITE, PRIX, MONTANT = "Quantité", "Prix unitaire", "Montant"
COLONNES = (BON, PATIENT, JOUR, CODE, ACTE, QUANTITE, PRIX, MONTANT)
LARGEURS = {BON: 16, PATIENT: 34, JOUR: 15, CODE: 16, ACTE: 44, QUANTITE: 10, PRIX: 14, MONTANT: 14}
TEXTES = {BON: "numero_bon", PATIENT: "patient", CODE: "code", ACTE: "libelle"}
NOMBRES = {QUANTITE: "quantite", PRIX: "prix_unitaire", MONTANT: "montant"}

VIDE = "Le fichier ne contient aucune ligne."
AUTRE_PRESTATAIRE = "La feuille « {lue} » est celle d'un autre prestataire : il faut « {feuille} »."
JOUR_ILLISIBLE = "Date illisible : écrivez-la comme 28/12/2026."
JOUR_OBLIGATOIRE = "Date des soins obligatoire."
NOMBRE_OBLIGATOIRE = "Nombre obligatoire."
NOMBRE_ILLISIBLE = "Nombre illisible : écrivez par exemple 1210,50."
NOMBRE_DECIMALES = "Deux décimales au plus, sans séparateur de milliers."
NOMBRE_TROP_GRAND = "Nombre trop grand."

AIDE = (
    "Une ligne par acte facturé, exactement comme sur la facture du prestataire, erreurs "
    "comprises : le SIRH les signalera au contrôle.",
    "Le patient, la date des soins, la quantité, le prix unitaire et le montant sont obligatoires, "
    "et l'acte a au moins un code ou un libellé.",
    "Le numéro du bon s'écrit BS/26/00001. Laissez la case vide si la facture n'en donne pas.",
    "Le code de l'acte est celui de la grille tarifaire du prestataire.",
    "Les montants sont dans la devise de la facture, choisie dans le SIRH.",
    "Le fichier contient toutes les lignes de la facture : il remplace celles déjà enregistrées.",
    "Ne changez ni les titres des colonnes, ni le nom de la feuille.",
)


def feuille(prestataire: Prestataire) -> str:
    return "Facture " + re.sub(r"[\[\]:*?/\\]", "-", prestataire.code)


def modele(prestataire: Prestataire, lignes: Iterable[LigneFacture] = ()) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = feuille(prestataire)
    ecrire_entete(ws, [(titre, FOND) for titre in COLONNES], LARGEURS.__getitem__)
    derniere = 1
    for derniere, ligne in enumerate(lignes, start=2):
        for colonne, titre in enumerate(COLONNES, start=1):
            if titre in TEXTES:
                if valeur := getattr(ligne, TEXTES[titre]):
                    ecrire_texte(ws, derniere, colonne, valeur)
            elif titre == JOUR:
                ws.cell(row=derniere, column=colonne, value=ligne.date_soins)
            else:
                ws.cell(row=derniere, column=colonne, value=getattr(ligne, NOMBRES[titre]))
    for rang in range(2, derniere + 501):
        ws.cell(row=rang, column=1).number_format = "@"
        ws.cell(row=rang, column=3).number_format = "dd/mm/yyyy"
        ws.cell(row=rang, column=4).number_format = "@"
        for colonne in (7, 8):
            ws.cell(row=rang, column=colonne).number_format = "#,##0.00"
    ws.freeze_panes = "C2"
    ecrire_aide(wb, f"Facture de {prestataire}", AIDE)
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def _feuille(wb, prestataire: Prestataire):
    attendue = feuille(prestataire)
    noms = {texte(n).lower(): n for n in wb.sheetnames}
    if (nom := noms.get(attendue.lower())) is not None:
        return wb[nom]
    for cle, nom in noms.items():
        if cle.startswith("facture "):
            raise FichierInvalide(AUTRE_PRESTATAIRE.format(lue=nom, feuille=attendue))
    raise FichierInvalide(FEUILLE_MANQUANTE.format(feuille=attendue))


def _jour(valeur) -> date:
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    lu = texte(valeur)
    if not lu:
        raise ValueError(JOUR_OBLIGATOIRE)
    for forme in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(lu, forme).date()
        except ValueError:
            continue
    raise ValueError(JOUR_ILLISIBLE)


def _nombre(valeur, champ: str) -> Decimal:
    try:
        lu = decimal(valeur)
    except ValueError:
        raise ValueError(NOMBRE_ILLISIBLE) from None
    if lu is None:
        raise ValueError(NOMBRE_OBLIGATOIRE)
    modele_champ = LigneFacture._meta.get_field(champ)
    if abs(lu) >= 10 ** (modele_champ.max_digits - modele_champ.decimal_places):
        raise ValueError(NOMBRE_TROP_GRAND)
    # Typed as text, « 15.000 » may mean fifteen thousand: never read it as fifteen.
    ecrit = isinstance(valeur, str) and lu.as_tuple().exponent < -2
    arrondi = lu.quantize(Decimal("0.01"), ROUND_HALF_UP)
    if ecrit or abs(arrondi - lu) >= POUSSIERE:
        raise ValueError(NOMBRE_DECIMALES)
    if champ == "quantite" and arrondi <= 0:
        raise ValueError(QUANTITE_POSITIVE)
    if arrondi < 0:
        raise ValueError(MONTANT_POSITIF)
    return arrondi


def lire(contenu: bytes, prestataire: Prestataire) -> list[dict]:
    """The lines of the file, as factures.importer() takes them."""
    with ouvrir(contenu) as wb:
        rangees = _feuille(wb, prestataire).iter_rows(values_only=True)
        colonnes = lire_colonnes([texte(v) for v in next(rangees, ())], COLONNES)
        brutes = list(lignes_remplies(rangees, colonnes, LIGNES_MAX))
    if not brutes:
        raise FichierInvalide(VIDE)

    lignes, erreurs = [], []
    for numero, valeurs in brutes:
        ligne = {champ: texte(valeurs[titre]) for titre, champ in TEXTES.items()}
        fautes = []
        for titre, champ in TEXTES.items():
            maximum = LigneFacture._meta.get_field(champ).max_length
            if len(ligne[champ]) > maximum:
                fautes.append((titre, TROP_LONG.format(maximum=maximum)))
        if not ligne["patient"]:
            fautes.append((PATIENT, PATIENT_OBLIGATOIRE))
        if not (ligne["code"] or ligne["libelle"]):
            fautes.append((CODE, ACTE_OBLIGATOIRE))
        ligne["code"], ligne["numero_bon"] = (
            ligne["code"].upper(),
            numero_de_bon(ligne["numero_bon"]),
        )
        try:
            ligne["date_soins"] = _jour(valeurs[JOUR])
        except ValueError as probleme:
            fautes.append((JOUR, str(probleme)))
        for titre, champ in NOMBRES.items():
            try:
                ligne[champ] = _nombre(valeurs[titre], champ)
            except ValueError as probleme:
                fautes.append((titre, str(probleme)))
        erreurs += [{"ligne": numero, "colonne": c, "message": m} for c, m in fautes]
        lignes.append(ligne)
    if erreurs:
        raise FichierErrone(erreurs)
    return lignes
