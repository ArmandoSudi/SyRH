"""The Excel file of a price list (tariff grid D12, D13): the template, empty or filled, and its
reading, whole or refused with every error."""

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import PatternFill

from apps.core.classeurs import (
    COLONNE_DOUBLE,
    COLONNE_MANQUANTE,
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

from .models import DEVISE_INCONNUE, PRIX_POSITIF, Categories, Devise, Prestataire, Tarif

ACTES_MAX = 10_000
CODE, LIBELLE, CATEGORIE = "Code", "Libellé", "Catégorie"
PRIX, DEVISE = "Prix unitaire", "Devise"
COLONNES = (CODE, LIBELLE, CATEGORIE, PRIX, DEVISE)
LARGEURS = {CODE: 16, LIBELLE: 60, CATEGORIE: 28, PRIX: 16, DEVISE: 10}
FOND = PatternFill("solid", fgColor="2F6B3C")
CENT = Decimal("0.01")
POUSSIERE = Decimal("0.0001")  # what a formula leaves behind (D9)
PRIX_MAX = Decimal("9999999999.99")

AUTRE_PRESTATAIRE = "La feuille « {lue} » est celle d'un autre prestataire : il faut « {feuille} »."
COLONNE_INCONNUE = "La colonne « {colonne} » n'est pas une colonne du modèle."
VIDE = "Le fichier ne contient aucun acte."
REQUIS = {
    CODE: "Code obligatoire.",
    LIBELLE: "Libellé obligatoire.",
    PRIX: "Prix obligatoire.",
    DEVISE: "Devise obligatoire : USD ou CDF.",
}
TROP_LONG = "Texte trop long : {maximum} caractères au plus."
CODE_DOUBLE = "Ce code est déjà à la ligne {ligne}."
PRIX_ILLISIBLE = "Prix illisible : écrivez un nombre, par exemple 1210,50."
PRIX_DECIMALES = "Prix à deux décimales au plus, sans séparateur de milliers."
PRIX_TROP_GRAND = "Prix trop grand."

AIDE = (
    "Une ligne par acte. Le code, le libellé, le prix unitaire et la devise sont obligatoires ; "
    "la catégorie est facultative.",
    "Le code est celui du prestataire. Il ne figure qu'une fois, et il permet de retrouver l'acte "
    "d'une version à l'autre.",
    "La devise est USD ou CDF. SyRH ne convertit aucun prix.",
    "Le prix est supérieur à zéro, avec deux décimales au plus.",
    "Le fichier contient toute la grille : un acte qui n'y est pas n'aura plus de prix.",
    "Ne changez ni les titres des colonnes, ni le nom de la feuille.",
)
LONGUEURS = {
    titre: Tarif._meta.get_field(champ).max_length
    for titre, champ in ((CODE, "code"), (LIBELLE, "libelle"), (CATEGORIE, "categorie"))
}


def feuille(prestataire: Prestataire) -> str:
    """Named after the provider's code, without what Excel refuses in a sheet's name."""
    return "Tarifs " + re.sub(r"[\[\]:*?/\\]", "-", prestataire.code)


def modele(prestataire: Prestataire, tarifs: Iterable[Tarif] = ()) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = feuille(prestataire)
    ecrire_entete(ws, [(titre, FOND) for titre in COLONNES], LARGEURS.__getitem__)
    ligne = 1
    for ligne, t in enumerate(tarifs, start=2):
        for colonne, valeur in ((1, t.code), (2, t.libelle), (3, t.categorie), (5, t.devise)):
            if valeur:
                ecrire_texte(ws, ligne, colonne, valeur)
        ws.cell(row=ligne, column=4, value=t.prix).number_format = "#,##0.00"
    # Codes typed in an empty row stay text too.
    for libre in range(ligne + 1, ligne + 501):
        ws.cell(row=libre, column=1).number_format = "@"
        ws.cell(row=libre, column=4).number_format = "#,##0.00"
    ws.freeze_panes = "C2"
    ecrire_aide(wb, f"Grille tarifaire de {prestataire}", AIDE)
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def _feuille(wb, prestataire: Prestataire):
    attendue = feuille(prestataire)
    noms = {texte(n).lower(): n for n in wb.sheetnames}
    if (nom := noms.get(attendue.lower())) is not None:
        return wb[nom]
    for cle, nom in noms.items():
        if cle.startswith("tarifs "):
            raise FichierInvalide(AUTRE_PRESTATAIRE.format(lue=nom, feuille=attendue))
    raise FichierInvalide(FEUILLE_MANQUANTE.format(feuille=attendue))


def lire_colonnes(entetes: list[str], attendues: tuple[str, ...]) -> dict[int, str]:
    """The position of each column of a template, in any order (the invoices use it too)."""
    connues = {titre.lower(): titre for titre in attendues}
    resultat: dict[int, str] = {}
    for position, entete in enumerate(entetes):
        if not entete:
            continue
        colonne = connues.get(entete.lower())
        if colonne is None:
            raise FichierInvalide(COLONNE_INCONNUE.format(colonne=entete))
        if colonne in resultat.values():
            raise FichierInvalide(COLONNE_DOUBLE.format(colonne=entete))
        resultat[position] = colonne
    for attendue in attendues:
        if attendue not in resultat.values():
            raise FichierInvalide(COLONNE_MANQUANTE.format(colonne=attendue))
    return resultat


def _prix(valeur) -> Decimal:
    try:
        lu = decimal(valeur)
    except ValueError:
        raise ValueError(PRIX_ILLISIBLE) from None
    if lu is None:
        raise ValueError(REQUIS[PRIX])
    if lu > PRIX_MAX:
        raise ValueError(PRIX_TROP_GRAND)
    # Typed as text, « 15.000 » may mean fifteen thousand: never read it as fifteen.
    ecrit = isinstance(valeur, str) and lu.as_tuple().exponent < -2
    prix = lu.quantize(CENT, ROUND_HALF_UP)
    if lu > 0 and (ecrit or abs(prix - lu) >= POUSSIERE):
        raise ValueError(PRIX_DECIMALES)
    if prix <= 0:
        raise ValueError(PRIX_POSITIF)
    return prix


def lire(contenu: bytes, prestataire: Prestataire) -> list[dict]:
    """The acts of the file, as tarifs.creer() takes them."""
    with ouvrir(contenu) as wb:
        lignes = _feuille(wb, prestataire).iter_rows(values_only=True)
        colonnes = lire_colonnes([texte(v) for v in next(lignes, ())], COLONNES)
        brutes = list(lignes_remplies(lignes, colonnes, ACTES_MAX))
    if not brutes:
        raise FichierInvalide(VIDE)

    actes, erreurs = [], []
    vus: dict[str, int] = {}
    categories = Categories()

    def erreur(ligne: int, colonne: str, message: str) -> None:
        erreurs.append({"ligne": ligne, "colonne": colonne, "message": message})

    for numero, valeurs in brutes:
        textes = {c: texte(valeurs[c]) for c in (CODE, LIBELLE, CATEGORIE, DEVISE)}
        code = textes[CODE] = textes[CODE].upper()
        devise = textes[DEVISE] = textes[DEVISE].upper()
        for colonne, lu in textes.items():
            if not lu and colonne in REQUIS:
                erreur(numero, colonne, REQUIS[colonne])
            elif len(lu) > (maximum := LONGUEURS.get(colonne, 250)):
                erreur(numero, colonne, TROP_LONG.format(maximum=maximum))
        if code and code in vus:
            erreur(numero, CODE, CODE_DOUBLE.format(ligne=vus[code]))
        vus.setdefault(code, numero)
        if devise and devise not in Devise.values:
            erreur(numero, DEVISE, DEVISE_INCONNUE)
        try:
            prix = _prix(valeurs[PRIX])
        except ValueError as probleme:
            erreur(numero, PRIX, str(probleme))
            continue
        categorie = textes[CATEGORIE]
        actes.append({
            "code": code, "libelle": textes[LIBELLE], "prix": prix, "devise": devise,
            "categorie": categories.ecrire(categorie) if categorie else "",
        })  # fmt: skip
    if erreurs:
        raise FichierErrone(erreurs)
    return actes
