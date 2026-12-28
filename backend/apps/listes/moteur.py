"""Checking a list's definition, reading it, and writing its two files (D3, D5 to D7)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO
from xml.sax.saxutils import escape

from django.core.exceptions import ValidationError
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

from apps.agents.recherche import sans_accents
from apps.core.classeurs import ecrire_entete, ecrire_ligne
from apps.core.pdf import ARPTC, BLEU, FILET, FOND, GRIS, TEXTE, style
from apps.referentiels.models import fr
from apps.social.tarifs_fichier import FOND as FOND_EXCEL

from .sources import SOURCES, Colonne, Demande, Nature, Source

COLONNES_MAX, FILTRES_MAX, TRIS_MAX = 40, 10, 3
PDF_COLONNES_MAX, PDF_LIGNES_MAX = 12, 3000
SOURCE_INCONNUE = "Choisissez une source."
SANS_COLONNE = "Choisissez au moins une colonne."
TROP = "{maximum} {quoi} au plus."
COLONNE_REFUSEE = "La colonne « {cle} » n'existe pas ou ne vous est pas ouverte."
FILTRE_REFUSE = "Le filtre sur « {libelle} » n'est pas complet."
PDF_LARGE = f"Le PDF tient {PDF_COLONNES_MAX} colonnes : retirez-en, ou choisissez Excel."
PDF_LONG = f"Le PDF tient {PDF_LIGNES_MAX} lignes : ajoutez un filtre, ou choisissez Excel."

VIDES = ("vide", "rempli")
OPERATEURS = {
    Nature.TEXTE: ("contient", *VIDES),
    Nature.CHOIX: ("parmi", "sauf", *VIDES),
    Nature.DATE: ("entre", *VIDES),
    Nature.NOMBRE: ("entre", *VIDES),
}


@dataclass(frozen=True)
class Resultat:
    source: Source
    colonnes: list[Colonne]
    lignes: list[list]


def _plat(texte: str) -> str:
    return sans_accents(str(texte)).casefold()


def _borne(nature: str, valeur):
    if valeur in (None, ""):
        return None
    return date.fromisoformat(valeur) if nature == Nature.DATE else Decimal(str(valeur))


def _valeur(colonne: Colonne, operateur: str, valeur):
    """What a filter compares with; ValueError when it is not complete."""
    if operateur in VIDES:
        return None
    if operateur == "contient":
        if not isinstance(valeur, str) or not valeur.strip():
            raise ValueError(valeur)
        return valeur.strip()[:200]
    if not isinstance(valeur, list):
        raise ValueError(valeur)
    if operateur == "entre":
        bornes = [_borne(colonne.nature, v) for v in valeur]
        if len(bornes) != 2 or bornes == [None, None]:
            raise ValueError(valeur)
        return bornes
    if not valeur or len(valeur) > 500 or not all(isinstance(v, str) for v in valeur):
        raise ValueError(valeur)
    return valeur


def _filtre(colonne: Colonne, operateur: str, valeur) -> Callable[[object], bool]:
    attendu = _valeur(colonne, operateur, valeur)
    if operateur == "vide":
        return lambda v: v is None
    if operateur == "rempli":
        return lambda v: v is not None
    if operateur == "contient":
        mots = _plat(attendu).split()
        return lambda v: v is not None and all(mot in _plat(v) for mot in mots)
    if operateur == "parmi":
        return lambda v: ("" if v is None else v) in attendu
    if operateur == "sauf":
        return lambda v: ("" if v is None else v) not in attendu
    bas, haut = attendu
    return lambda v: v is not None and (bas is None or v >= bas) and (haut is None or v <= haut)


def _colonne(permises: dict[str, Colonne], cle, erreurs: list[str]) -> Colonne | None:
    colonne = permises.get(cle) if isinstance(cle, str) else None
    if colonne is None:
        erreurs.append(COLONNE_REFUSEE.format(cle=cle))
    return colonne


def verifier(definition, user) -> dict:
    """The definition with nothing but what is known, or a ValidationError by field."""
    if not isinstance(definition, dict):
        raise ValidationError({"source": [SOURCE_INCONNUE]})
    cle = definition.get("source")
    source = SOURCES.get(cle) if isinstance(cle, str) else None
    if source is None:
        raise ValidationError({"source": [SOURCE_INCONNUE]})
    permises = source.permises(user)
    listes = {}
    erreurs: dict[str, list[str]] = {"colonnes": [], "filtres": [], "tris": []}
    for nom, maximum, quoi in (("colonnes", COLONNES_MAX, "colonnes"),
                               ("filtres", FILTRES_MAX, "filtres"),
                               ("tris", TRIS_MAX, "tris")):  # fmt: skip
        lu = definition.get(nom) or []
        listes[nom] = lu if isinstance(lu, list) else []
        if len(listes[nom]) > maximum:
            erreurs[nom].append(TROP.format(maximum=maximum, quoi=quoi))
    if not listes["colonnes"]:
        erreurs["colonnes"].append(SANS_COLONNE)

    colonnes = [c.cle for cle in listes["colonnes"]
                if (c := _colonne(permises, cle, erreurs["colonnes"]))]  # fmt: skip
    filtres, tris = [], []
    for f in listes["filtres"]:
        f = f if isinstance(f, dict) else {}
        colonne = _colonne(permises, f.get("colonne"), erreurs["filtres"])
        if colonne is None:
            continue
        operateur, valeur = f.get("operateur"), f.get("valeur")
        try:
            if operateur not in OPERATEURS[colonne.nature]:
                raise ValueError(operateur)
            _valeur(colonne, operateur, valeur)
        except (ValueError, TypeError, InvalidOperation):
            erreurs["filtres"].append(FILTRE_REFUSE.format(libelle=colonne.libelle))
            continue
        filtres.append({"colonne": colonne.cle, "operateur": operateur,
                        "valeur": None if operateur in VIDES else valeur})  # fmt: skip
    for t in listes["tris"]:
        t = t if isinstance(t, dict) else {}
        if colonne := _colonne(permises, t.get("colonne"), erreurs["tris"]):
            tris.append({"colonne": colonne.cle, "decroissant": bool(t.get("decroissant"))})
    if erreurs := {champ: messages for champ, messages in erreurs.items() if messages}:
        raise ValidationError(erreurs)
    return {
        "source": source.cle, "colonnes": list(dict.fromkeys(colonnes)), "filtres": filtres,
        "tris": tris,
    }  # fmt: skip


def _lue(colonne: Colonne, fiche):
    valeur = colonne.lire(fiche)
    return None if valeur == "" else valeur


def executer(definition: dict, demande: Demande) -> Resultat:
    """`definition` comes from verifier(). A column is read once a row."""
    source = SOURCES[definition["source"]]
    toutes = {c.cle: c for c in source.colonnes}
    colonnes = [toutes[cle] for cle in definition["colonnes"]]
    filtres = [
        (toutes[f["colonne"]], _filtre(toutes[f["colonne"]], f["operateur"], f["valeur"]))
        for f in definition["filtres"]
    ]
    gardees = [
        fiche
        for fiche in source.lignes(demande)
        if all(accepte(_lue(colonne, fiche)) for colonne, accepte in filtres)
    ]
    # Stable sorts, the last criterion first; the empty values are always at the end (A2).
    for tri in reversed(definition["tris"]):
        colonne = toutes[tri["colonne"]]
        lues = [(_lue(colonne, fiche), fiche) for fiche in gardees]
        pleines = [paire for paire in lues if paire[0] is not None]
        pleines.sort(
            key=lambda p: _plat(p[0]) if isinstance(p[0], str) else p[0],
            reverse=tri["decroissant"],
        )
        gardees = [f for _, f in pleines] + [f for valeur, f in lues if valeur is None]
    return Resultat(source, colonnes, [[_lue(c, f) for c in colonnes] for f in gardees])


def valeurs(source: Source, colonne: Colonne, demande: Demande) -> list[str]:
    """The values present in a column of choices, "" for none."""
    lues = {_lue(colonne, fiche) or "" for fiche in source.lignes(demande)}
    return sorted(lues, key=lambda v: (v == "", _plat(v)))


def ecrire(valeur) -> str:
    if valeur is None:
        return ""
    return fr(valeur) if isinstance(valeur, date) else str(valeur)


def decrire(definition: dict) -> list[str]:
    """The filters in words, at the head of the files."""
    colonnes = {c.cle: c for c in SOURCES[definition["source"]].colonnes}
    phrases = []
    for f in definition["filtres"]:
        colonne, operateur, valeur = colonnes[f["colonne"]], f["operateur"], f["valeur"]
        if operateur in VIDES:
            suite = "non renseigné" if operateur == "vide" else "renseigné"
        elif operateur == "contient":
            suite = f"contient « {valeur} »"
        elif operateur == "entre":
            bas, haut = (ecrire(_borne(colonne.nature, v)) for v in valeur)
            suite = " ".join(
                filter(None, (bas and f"à partir de {bas}", haut and f"jusqu'à {haut}"))
            )
        else:
            mots = ", ".join(v or "non renseigné" for v in valeur)
            suite = f"sauf {mots}" if operateur == "sauf" else mots
        phrases.append(f"{colonne.libelle} : {suite}")
    return phrases


def quand(source: Source, demande: Demande) -> str:
    if source.periode:
        return f"Du {fr(demande.du)} au {fr(demande.au)}"
    return f"Situation au {fr(demande.jour)}"


def excel(titre: str, definition: dict, demande: Demande, lu: Resultat) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Liste"
    largeurs = {c.libelle: c.largeur for c in lu.colonnes}
    ecrire_entete(ws, [(c.libelle, FOND_EXCEL) for c in lu.colonnes], largeurs.get)
    ws.freeze_panes = "A2"
    for rang, ligne in enumerate(lu.lignes, start=2):
        ecrire_ligne(ws, rang, ligne)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(lu.colonnes))}{len(lu.lignes) + 1}"
    infos = wb.create_sheet("Critères")
    infos.column_dimensions["A"].width = 100
    entete = [titre, quand(lu.source, demande), *decrire(definition), f"{len(lu.lignes)} lignes"]
    for rang, texte in enumerate(entete, start=1):
        ecrire_ligne(infos, rang, [texte])
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def pdf(titre: str, definition: dict, demande: Demande, lu: Resultat) -> bytes:
    if len(lu.colonnes) > PDF_COLONNES_MAX:
        raise ValidationError({"colonnes": [PDF_LARGE]})
    if len(lu.lignes) > PDF_LIGNES_MAX:
        raise ValidationError({"filtres": [PDF_LONG]})
    taille = 8 if len(lu.colonnes) <= 8 else 7
    texte, chiffre = style("cellule", taille), style("nombre", taille, alignment=2)
    styles = [chiffre if c.nature == Nature.NOMBRE else texte for c in lu.colonnes]
    rangs = [[Paragraph(f"<b>{escape(c.libelle)}</b>", s)
              for c, s in zip(lu.colonnes, styles, strict=True)]]  # fmt: skip
    rangs += [
        [Paragraph(escape(ecrire(v)), s) for v, s in zip(ligne, styles, strict=True)]
        for ligne in lu.lignes
    ]
    page = landscape(A4)
    utile = page[0] - 24 * mm
    poids = [max(c.largeur, 11) for c in lu.colonnes]
    table = Table(
        rangs, colWidths=[utile * p / sum(poids) for p in poids], repeatRows=1,
        style=[("BACKGROUND", (0, 0), (-1, 0), FOND), ("LINEBELOW", (0, 0), (-1, -1), 0.4, FILET),
               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3),
               ("RIGHTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 2),
               ("BOTTOMPADDING", (0, 0), (-1, -1), 3)],
    )  # fmt: skip
    n = len(lu.lignes)
    sous = [quand(lu.source, demande), *decrire(definition), f"{n} ligne{'s' if n > 1 else ''}"]
    contenu = [
        Paragraph(escape(ARPTC), style("arptc", 8, GRIS)),
        Spacer(0, 1.5 * mm),
        Paragraph(f"<b>{escape(titre)}</b>", style("titre", 15, BLEU)),
        Spacer(0, 1.5 * mm),
        Paragraph(escape(" · ".join(sous)), style("sous", 8.5, GRIS)),
        Spacer(0, 4 * mm),
        table,
    ]
    edite = f"Édité le {fr(timezone.localdate())}"

    def pied(canvas, document) -> None:
        canvas.saveState()
        canvas.setFont(TEXTE, 7.5)
        canvas.setFillColor(GRIS)
        canvas.drawString(12 * mm, 8 * mm, edite)
        canvas.drawRightString(page[0] - 12 * mm, 8 * mm, f"Page {document.page}")
        canvas.restoreState()

    sortie = BytesIO()
    SimpleDocTemplate(
        sortie, pagesize=page, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm,
        bottomMargin=15 * mm, title=titre, author=ARPTC, creator="SyRH",
    ).build(contenu, onFirstPage=pied, onLaterPages=pied)  # fmt: skip
    return sortie.getvalue()
