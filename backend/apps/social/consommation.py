"""What the care cost (specs/2026-12-28-medical-consumption): the amounts admitted by the validated
invoices, by agent, beneficiary, provider or month. The only reading of the medical expense."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.db import models
from django.db.models import Count, F, Q, Sum
from openpyxl import Workbook

from apps.core.classeurs import ecrire_entete, ecrire_texte
from apps.validations.models import StatutOperation

from .controle import Anomalie
from .models import BonDeSoins, Devise, EtatFacture, FactureSoins, LigneFacture
from .tarifs_fichier import FOND

ZERO = Decimal(0)
SANS_BON = "Sans bon rattaché"


class Groupe(models.TextChoices):
    AGENT = "agent", "Agent"
    BENEFICIAIRE = "beneficiaire", "Bénéficiaire"
    PRESTATAIRE = "prestataire", "Prestataire"
    MOIS = "mois", "Mois"


@dataclass(frozen=True)
class Demande:
    """What is read: the months of the invoices, both included (D2)."""

    groupe: Groupe
    du: date
    au: date
    prestataire: int | None = None
    agent: int | None = None


@dataclass
class Rang:
    cle: str
    nom: str
    detail: str = ""
    agent: int | None = None
    bons: set[int] = field(default_factory=set)
    actes: int = 0
    montants: dict[str, Decimal] = field(default_factory=lambda: dict.fromkeys(Devise.values, ZERO))


@dataclass
class Consommation:
    demande: Demande
    rangs: list[Rang]
    # What the invoices pay below their lines, by currency (D6).
    reductions: dict[str, Decimal]
    # What ARPTC pays; for one agent, what the lines admit.
    totaux: dict[str, Decimal]


def factures(demande: Demande) -> models.QuerySet:
    """The validated invoices of the period (D1, D2)."""
    lues = FactureSoins.objects.filter(
        etat=EtatFacture.SAISIE, operation__statut=StatutOperation.VALIDEE,
        mois__gte=demande.du, mois__lte=demande.au,
    )  # fmt: skip
    return lues.filter(prestataire=demande.prestataire) if demande.prestataire else lues


def lignes(demande: Demande) -> models.QuerySet:
    """Their acts that ARPTC pays."""
    return LigneFacture.objects.filter(
        facture__in=factures(demande), retiree=False, retenu__gt=0
    ).order_by()


def rattachees() -> Q:
    """The lines whose voucher says whose care it is (D5)."""
    ailleurs = Q(numero_bon="")
    for code in (Anomalie.SANS_BON, Anomalie.PATIENT):
        ailleurs |= Q(constats__contains=[[code.value]])
    return ~ailleurs


def bons_de(numeros: Iterable[str], agent: int | None = None) -> dict[str, BonDeSoins]:
    lus = BonDeSoins.objects.filter(numero__in=set(numeros))
    return {bon.numero: bon for bon in (lus.filter(agent=agent) if agent else lus)}


def consommation(demande: Demande) -> Consommation:
    lues = lignes(demande).annotate(rattachee=models.ExpressionWrapper(
        rattachees(), output_field=models.BooleanField()
    ))  # fmt: skip
    groupes = list(
        lues.values(
            "numero_bon", "rattachee", "facture__mois", "facture__devise", "facture__prestataire",
            chez_code=F("facture__prestataire__code"), chez=F("facture__prestataire__nom"),
        ).annotate(actes=Count("pk"), montant=Sum("retenu"))
    )  # fmt: skip
    bons = bons_de((g["numero_bon"] for g in groupes if g["rattachee"]), demande.agent)
    rangs: dict[str, Rang] = {}
    for g in groupes:
        bon = bons.get(g["numero_bon"]) if g["rattachee"] else None
        if demande.agent and bon is None:
            continue
        rang = _rang(demande.groupe, g, bon)
        rang = rangs.setdefault(rang.cle, rang)
        if bon:
            rang.bons.add(bon.pk)
        rang.actes += g["actes"]
        rang.montants[g["facture__devise"]] += g["montant"]
    reductions = dict.fromkeys(Devise.values, ZERO)
    totaux = {d: sum((r.montants[d] for r in rangs.values()), ZERO) for d in Devise.values}
    if not demande.agent:
        for r in _reductions(demande):
            reductions[r["devise"]] += r["ecart"]
            totaux[r["devise"]] -= r["ecart"]
            if rang := rangs.get(_cle(demande.groupe, r["prestataire"], r["mois"])):
                rang.montants[r["devise"]] -= r["ecart"]
    return Consommation(demande, _ordonner(demande.groupe, rangs.values()), reductions, totaux)


def _reductions(demande: Demande) -> models.QuerySet:
    """The invoices paid below what their lines admit."""
    admis = Sum("lignes__retenu", filter=Q(lignes__retiree=False), default=ZERO)
    return (
        factures(demande)
        .order_by()
        .annotate(ecart=admis - F("a_payer"))
        .filter(ecart__gt=0)
        .values("devise", "prestataire", "mois", "ecart")
    )


def _cle(groupe: Groupe, prestataire: int, mois: date) -> str:
    """The provider's row or the month's; no agent's row bears a reduction."""
    if groupe == Groupe.PRESTATAIRE:
        return str(prestataire)
    return f"{mois:%Y-%m}" if groupe == Groupe.MOIS else ""


def _rang(groupe: Groupe, g: dict, bon: BonDeSoins | None) -> Rang:
    cle = _cle(groupe, g["facture__prestataire"], g["facture__mois"])
    if groupe == Groupe.PRESTATAIRE:
        return Rang(cle, g["chez"], g["chez_code"])
    if groupe == Groupe.MOIS:
        return Rang(cle, f"{g['facture__mois']:%m/%Y}")
    if bon is None:
        return Rang("sans", SANS_BON)
    if groupe == Groupe.AGENT:
        return Rang(str(bon.agent_id), bon.agent_nom, bon.agent_matricule, bon.agent_id)
    qui = f"{bon.agent_id}-{bon.conjoint_id or ''}-{bon.enfant_id or ''}"
    de = "" if bon.agent_nom == bon.beneficiaire_nom else f" de {bon.agent_nom}"
    return Rang(qui, bon.beneficiaire_nom, f"{bon.lien.label}{de}", bon.agent_id)


def _ordonner(groupe: Groupe, rangs: Iterable[Rang]) -> list[Rang]:
    """The months in order; the others by amount, those without a voucher last."""
    if groupe == Groupe.MOIS:
        return sorted(rangs, key=lambda r: r.cle)
    return sorted(
        rangs, key=lambda r: (r.cle == "sans", -r.montants["USD"], -r.montants["CDF"], r.nom)
    )


# The file (D7).

ACTES = {
    "Mois": 11, "Prestataire": 34, "Facture": 22, "Bon": 16, "Matricule": 18, "Agent": 34,
    "Bénéficiaire": 34, "Soins": 13, "Acte": 48, "Montant admis": 16, "Devise": 9,
}  # fmt: skip


def classeur(lue: Consommation) -> bytes:
    demande = lue.demande
    wb = Workbook()
    ws = wb.active
    ws.title = "Consommation"
    titres = (demande.groupe.label, "Précision", "Bons", "Actes", "USD", "CDF")
    ecrire_entete(ws, [(t, FOND) for t in titres],
                  lambda t: 40 if t in titres[:2] else 16)  # fmt: skip
    lignes_ = [
        (r.nom, r.detail, len(r.bons), r.actes, r.montants["USD"], r.montants["CDF"])
        for r in lue.rangs
    ]
    if any(lue.reductions.values()) and demande.groupe in (Groupe.AGENT, Groupe.BENEFICIAIRE):
        moins = [-lue.reductions[d] for d in ("USD", "CDF")]
        lignes_.append(("Réductions des factures", "", None, None, *moins))
    lignes_.append(("Total", f"{demande.du:%m/%Y} à {demande.au:%m/%Y}", None, None,
                    lue.totaux["USD"], lue.totaux["CDF"]))  # fmt: skip
    for rang, valeurs in enumerate(lignes_, start=2):
        _ecrire(ws, rang, valeurs)
    ws.freeze_panes = "B2"
    _actes(wb.create_sheet("Actes"), demande)
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def _ecrire(ws, rang: int, valeurs: Iterable) -> None:
    for colonne, valeur in enumerate(valeurs, start=1):
        if isinstance(valeur, str):
            ecrire_texte(ws, rang, colonne, valeur)
        elif valeur is not None:
            cellule = ws.cell(row=rang, column=colonne, value=valeur)
            if isinstance(valeur, Decimal):
                cellule.number_format = "#,##0.00"
            elif isinstance(valeur, date):
                cellule.number_format = "dd/mm/yyyy"


def _actes(ws, demande: Demande) -> None:
    ecrire_entete(ws, [(t, FOND) for t in ACTES], ACTES.get)
    ws.freeze_panes = "A2"
    lues = (
        lignes(demande)
        .select_related("facture__prestataire")
        .annotate(rattachee=models.ExpressionWrapper(
            rattachees(), output_field=models.BooleanField()
        ))
        .order_by("facture__mois", "facture__prestataire__nom", "facture", "rang")
    )  # fmt: skip
    lues = list(lues)
    bons = bons_de((ligne.numero_bon for ligne in lues if ligne.rattachee), demande.agent)
    rang = 1
    for ligne in lues:
        bon = bons.get(ligne.numero_bon) if ligne.rattachee else None
        if demande.agent and bon is None:
            continue
        rang += 1
        qui = (bon.agent_matricule, bon.agent_nom, bon.beneficiaire_nom) if bon else (
            "", SANS_BON, ligne.patient)  # fmt: skip
        facture = ligne.facture
        _ecrire(ws, rang, (
            f"{facture.mois:%m/%Y}", facture.prestataire.nom, facture.numero, ligne.numero_bon,
            *qui, ligne.date_soins, " — ".join(filter(None, (ligne.code, ligne.libelle))),
            ligne.retenu, facture.devise,
        ))  # fmt: skip
