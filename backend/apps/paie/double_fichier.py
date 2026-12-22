"""The Excel template of the official figures of a month, and its reading (parallel run D6 to D8,
specs/2026-12-22-parallel-run): one row per agent, one column per pay item.

A structural problem refuses the file at once (FichierInvalide); the errors of the cells are
gathered and refuse it together (FichierErrone)."""

import re
import zipfile
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from io import BytesIO

from django.db.models import Q
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import Agent

from .controle_fichiers import nombre
from .ecarts import nom_mois
from .models import NatureRubrique, RubriquePaie
from .tarifs import cle

TAILLE_MAX = 5 * 1024 * 1024
LIGNES_MAX = 5000
ERREURS_MAX = 200

FEUILLE = "Paie {mois:%Y-%m}"
MATRICULE, NOM = "Matricule", "Agent"
AUTRES_GAINS, AUTRES_RETENUES, NET = "Autres gains", "Autres retenues", "Net à payer"
MAXIMUM = Decimal("99999999.99")
CENT = Decimal("0.01")

PAS_XLSX = "Le fichier n'est pas un classeur Excel (.xlsx) : utilisez le modèle fourni."
TROP_GROS = "Le fichier dépasse 5 Mo."
TROP_DE_LIGNES = f"Le fichier dépasse {LIGNES_MAX} lignes."
AUTRE_MOIS = "Ce fichier est celui de la paie {lu} : téléchargez le modèle de {mois}."
FEUILLE_MANQUANTE = "La feuille « {feuille} » manque : utilisez le modèle fourni."
COLONNE_MANQUANTE = "La colonne « {colonne} » manque."
COLONNE_INCONNUE = (
    "La colonne « {colonne} » n'est pas une rubrique du modèle : portez ses montants dans "
    f"« {AUTRES_GAINS} » ou « {AUTRES_RETENUES} »."
)
COLONNE_DOUBLE = "La colonne « {colonne} » est présente deux fois."
VIDE = "Le fichier ne contient aucun agent."

MATRICULE_REQUIS = "Matricule obligatoire."
MATRICULE_INCONNU = "Aucun agent n'a ce matricule dans SyRH."
MATRICULE_DOUBLE = "Ce matricule est déjà à la ligne {ligne}."
NET_REQUIS = "Net à payer obligatoire."
MONTANT_ILLISIBLE = "Montant illisible : écrivez un nombre, par exemple 1210,50."
NET_FAUX = "Les rubriques de la ligne donnent {calcule}, pas {net}."


class FichierInvalide(ValueError):
    """The file cannot be read as the template."""


class FichierErrone(Exception):
    """The errors of the cells: ligne, colonne, message."""

    def __init__(self, erreurs: list[dict]):
        super().__init__(f"{len(erreurs)} erreurs")
        self.erreurs = erreurs


def rubriques(mois: date) -> list[RubriquePaie]:
    """The items of the month, the employer's shares left out; one per key: an item replaced by
    another of the same role in the month counts once, the latest."""
    N = NatureRubrique
    ouvertes = (
        RubriquePaie.objects.filter(
            Q(date_fermeture=None) | Q(date_fermeture__gt=mois),
            date_ouverture__lte=fin_du_mois(mois),
        )
        .exclude(nature=N.COTISATION_PATRONALE)
        .order_by("date_ouverture", "pk")
    )
    par_cle = {cle(r): r for r in ouvertes}
    rang = N.values.index
    return sorted(par_cle.values(), key=lambda r: (rang(r.nature), r.ordre, r.code))


def titre(rubrique: RubriquePaie) -> str:
    """The code makes the column known whatever its label becomes."""
    return f"{rubrique.libelle} [{rubrique.code}]"


# The template (D6).

ENTETE = Font(bold=True, color="FFFFFF")
FONDS = {
    NatureRubrique.GAIN: PatternFill("solid", fgColor="2F6B3C"),
    NatureRubrique.RETENUE: PatternFill("solid", fgColor="9A3B2E"),
    NatureRubrique.AVANTAGE_LEGAL: PatternFill("solid", fgColor="2C5282"),
}
FOND = PatternFill("solid", fgColor="3F4A2C")
AIDE = (
    "Une ligne par agent payé par la paie officielle, une colonne par rubrique, en USD.",
    "Vert : gains. Bleu : avantages légaux. Rouge : retenues, à écrire sans signe moins.",
    "Une case vide vaut zéro. Un rappel en moins s'écrit avec un signe moins.",
    f"« {AUTRES_GAINS} » et « {AUTRES_RETENUES} » reçoivent ce que la paie officielle a payé ou "
    "retenu et que SyRH n'a pas en rubrique.",
    f"« {NET} » est obligatoire : gains et avantages, moins les retenues, au centime.",
    "Supprimez la ligne d'un agent que la paie officielle n'a pas payé. Ajoutez une ligne pour un "
    "agent absent de la liste.",
    "Ne changez ni les titres des colonnes, ni le nom de la feuille.",
)


def modele(mois: date, agents: list[tuple[str, str]]) -> bytes:
    """`agents`: the matricule and the name of those SyRH pays. No figure of SyRH (D6)."""
    wb = Workbook()
    ws = wb.active
    ws.title = FEUILLE.format(mois=mois)
    choisies = rubriques(mois)
    titres = [
        (MATRICULE, FOND), (NOM, FOND), *((titre(r), FONDS[r.nature]) for r in choisies),
        (AUTRES_GAINS, FONDS[NatureRubrique.GAIN]),
        (AUTRES_RETENUES, FONDS[NatureRubrique.RETENUE]), (NET, FOND),
    ]  # fmt: skip
    for colonne, (texte, fond) in enumerate(titres, start=1):
        cellule = ws.cell(row=1, column=colonne, value=texte)
        cellule.font, cellule.fill = ENTETE, fond
        cellule.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(colonne)].width = 34 if texte == NOM else 17
    for ligne, (matricule, nom) in enumerate(agents, start=2):
        for colonne, valeur in ((1, matricule), (2, nom)):
            cellule = ws.cell(row=ligne, column=colonne, value=valeur)
            cellule.data_type = "s"
        for colonne in range(3, len(titres) + 1):
            ws.cell(row=ligne, column=colonne).number_format = "#,##0.00"
    ws.freeze_panes = "C2"
    aide = wb.create_sheet("Mode d'emploi")
    aide.column_dimensions["A"].width = 110
    for texte in (f"Paie officielle de {nom_mois(f'{mois:%Y-%m}')}", *AIDE):
        aide.append([texte])
        aide.cell(row=aide.max_row, column=1).alignment = Alignment(wrap_text=True)
    aide["A1"].font = Font(bold=True, size=13)
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


# Its reading (D7, D8).


def _texte(valeur) -> str:
    return "" if valeur is None else " ".join(str(valeur).split())


def _montant(valeur) -> Decimal:
    """A number, or its French writing; to the cent, as a formula may leave a dust of decimals."""
    if isinstance(valeur, bool):
        raise ValueError(MONTANT_ILLISIBLE)
    texte = re.sub(r"\s", "", _texte(valeur)).replace("−", "-").replace(",", ".")
    if not texte:
        return Decimal("0.00")
    try:
        montant = Decimal(texte)
        if not montant.is_finite() or abs(montant) > MAXIMUM:
            raise ValueError(MONTANT_ILLISIBLE)
        return montant.quantize(CENT, ROUND_HALF_UP)
    except InvalidOperation:
        raise ValueError(MONTANT_ILLISIBLE) from None


def _feuille(wb, mois: date):
    attendue = FEUILLE.format(mois=mois)
    noms = {_texte(n).lower(): n for n in wb.sheetnames}
    if (nom := noms.get(attendue.lower())) is not None:
        return wb[nom]
    for nom in noms:
        if trouve := re.fullmatch(r"paie (\d{4}-(?:0[1-9]|1[0-2]))", nom):
            lu, voulu = nom_mois(trouve[1]), nom_mois(f"{mois:%Y-%m}")
            raise FichierInvalide(AUTRE_MOIS.format(lu=f"de {lu}", mois=voulu))
    raise FichierInvalide(FEUILLE_MANQUANTE.format(feuille=attendue))


def _colonnes(entetes: list[str], par_code: dict[str, RubriquePaie]) -> dict[int, object]:
    """By position, the item or the name of the fixed column. Every item of the template must be
    there, or its amounts would silently be zero."""
    fixes = {t.lower(): t for t in (MATRICULE, NOM, AUTRES_GAINS, AUTRES_RETENUES, NET)}
    resultat: dict[int, object] = {}
    for position, entete in enumerate(entetes):
        if not entete:
            continue
        code = re.search(r"\[([^\]]+)\]$", entete)
        colonne = par_code.get(code[1].strip()) if code else fixes.get(entete.lower())
        if colonne is None:
            raise FichierInvalide(COLONNE_INCONNUE.format(colonne=entete))
        if colonne in resultat.values():
            raise FichierInvalide(COLONNE_DOUBLE.format(colonne=entete))
        resultat[position] = colonne
    for attendue in (*fixes.values(), *par_code.values()):
        if attendue != NOM and attendue not in resultat.values():
            nom = attendue if isinstance(attendue, str) else titre(attendue)
            raise FichierInvalide(COLONNE_MANQUANTE.format(colonne=nom))
    return resultat


def lire(contenu: bytes, mois: date) -> dict:
    """The figures to keep (PaieOfficielle.donnees), or every reason to refuse the file."""
    if len(contenu) > TAILLE_MAX:
        raise FichierInvalide(TROP_GROS)
    try:
        wb = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError):
        raise FichierInvalide(PAS_XLSX) from None
    try:
        lignes = _feuille(wb, mois).iter_rows(values_only=True)
        choisies = rubriques(mois)
        colonnes = _colonnes([_texte(v) for v in next(lignes, ())], {r.code: r for r in choisies})
        brutes = []
        for numero, ligne in enumerate(lignes, start=2):
            valeurs = {c: ligne[i] if i < len(ligne) else None for i, c in colonnes.items()}
            if any(_texte(v) for v in valeurs.values()):
                if len(brutes) >= LIGNES_MAX:
                    raise FichierInvalide(TROP_DE_LIGNES)
                brutes.append((numero, valeurs))
    finally:
        wb.close()
    if not brutes:
        raise FichierInvalide(VIDE)
    return {
        "colonnes": [
            {"cle": cle(r), "code": r.code, "libelle": r.libelle, "nature": r.nature}
            for r in choisies
        ],
        "agents": _agents(brutes),
    }


def _agents(brutes: list[tuple[int, dict]]) -> dict[str, dict]:
    matricules = {_texte(v[MATRICULE]).upper() for _, v in brutes}
    connus = dict(Agent.objects.filter(matricule__in=matricules).values_list("matricule", "pk"))
    vus: dict[str, int] = {}
    agents: dict[str, dict] = {}
    erreurs: list[dict] = []

    def erreur(ligne: int, colonne: str, message: str) -> None:
        erreurs.append({"ligne": ligne, "colonne": colonne, "message": message})

    for numero, valeurs in brutes:
        matricule = _texte(valeurs[MATRICULE]).upper()
        if not matricule:
            erreur(numero, MATRICULE, MATRICULE_REQUIS)
        elif matricule not in connus:
            erreur(numero, MATRICULE, MATRICULE_INCONNU)
        elif matricule in vus:
            erreur(numero, MATRICULE, MATRICULE_DOUBLE.format(ligne=vus[matricule]))
        vus.setdefault(matricule, numero)
        lisible, montants = True, {}
        for colonne, valeur in valeurs.items():
            if colonne in (MATRICULE, NOM):
                continue
            nom = colonne if isinstance(colonne, str) else titre(colonne)
            if colonne == NET and not _texte(valeur):
                erreur(numero, NET, NET_REQUIS)
                lisible = False
                continue
            try:
                montants[colonne] = _montant(valeur)
            except ValueError as probleme:
                erreur(numero, nom, str(probleme))
                lisible = False
        if not lisible:
            continue
        net = montants.pop(NET)
        gains, retenues = montants.pop(AUTRES_GAINS), montants.pop(AUTRES_RETENUES)
        calcule = (
            gains
            - retenues
            + sum(-m if r.nature == NatureRubrique.RETENUE else m for r, m in montants.items())
        )
        if calcule != net:
            erreur(numero, NET, NET_FAUX.format(calcule=nombre(calcule), net=nombre(net)))
            continue
        if matricule in connus:
            agents[str(connus[matricule])] = {
                "postes": {cle(r): f"{m:.2f}" for r, m in montants.items() if m},
                "autres_gains": f"{gains:.2f}",
                "autres_retenues": f"{retenues:.2f}",
                "net": f"{net:.2f}",
            }
    if erreurs:
        raise FichierErrone(erreurs)
    return agents
