"""The transfer orders of a closed month: who is paid, on which account, and who is left out (bank
transfer D8 to D17, specs/2026-12-16-bank-transfer).

Everything comes from the payslips saved with the closing: no pay is computed here."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from apps.agents.ayants_droit import ayants_droit
from apps.agents.models import VALIDEE, Agent, CompteBancaire, Sortie, ferme_le
from apps.agents.releves import du_mois
from apps.referentiels.models import fr
from apps.validations.models import EN_COURS

from .double_paie import refus_de_payer
from .models import (
    BulletinPaie,
    CloturePaie,
    EtatPeriode,
    LigneVirement,
    OrdreVirement,
    PeriodePaie,
)

MINIMUM, MAXIMUM = 10, 500
PAS_CLOTURE = "Le mois {mois} n'est pas clôturé : un ordre de virement paie un mois clôturé."
SANS_CHIFFRES = "Les chiffres du mois {mois} n'ont pas été enregistrés avec sa clôture."
PERSONNE = "Aucun agent n'est à payer pour ce mois."
A_CHANGE = "Les virements à faire ont changé depuis l'affichage : relisez-les avant de continuer."
TROP_COURT = f"Écrivez le motif du retour en {MINIMUM} caractères au moins."
TROP_LONG = f"Le motif du retour ne dépasse pas {MAXIMUM} caractères."
DEJA_RETOURNE = "Ce virement est déjà signalé comme retourné."
PAS_RETOURNE = "Ce virement n'est pas signalé comme retourné."
PAYE_DEPUIS = "Cet agent est déjà dans un nouvel ordre : le retour ne s'annule plus."


class Motif(models.TextChoices):
    """Why an agent is left out (D11)."""

    DECES = "deces", "Agent décédé : à payer aux ayants droit"  # final settlement D15
    SANS_COMPTE = "sans_compte", "Aucun compte bancaire"
    EN_VALIDATION = "en_validation", "Compte en attente de validation"
    REJETE = "rejete", "Compte rejeté, à corriger"
    A_VENIR = "a_venir", "Compte valable plus tard"
    BANQUE_FERMEE = "banque_fermee", "Banque fermée"
    RETOUR = "retour", "Virement retourné par la banque"


@dataclass
class Paiement:
    """The net pay of a payslip and the account it goes to, or why it goes nowhere."""

    bulletin: BulletinPaie
    compte: CompteBancaire | None = None
    motif: str = ""
    detail: str = ""
    avis: str = ""


@dataclass
class Virements:
    """The transfers of a closing on a day."""

    jour: date
    total: Decimal = Decimal(0)
    agents: int = 0
    nuls: int = 0
    vire: Decimal = Decimal(0)
    vires: int = 0
    a_payer: list[Paiement] = field(default_factory=list)
    ecartes: list[Paiement] = field(default_factory=list)


def somme(paiements: Iterable[Paiement]) -> Decimal:
    return sum((p.bulletin.net for p in paiements), Decimal(0))


def empechement(periode: PeriodePaie) -> str:
    """Why no order can be made for the month, or "" (D8)."""
    mois = du_mois(periode.mois)
    if periode.etat != EtatPeriode.CLOTUREE:
        return PAS_CLOTURE.format(mois=mois)
    if periode.cloture.calcul is None:
        return SANS_CHIFFRES.format(mois=mois)
    return refus_de_payer(periode.mois)  # parallel run D4


def _destination(bulletin: BulletinPaie, agent: Agent, retournes: set[int], jour) -> Paiement:
    p = Paiement(bulletin)
    valides = agent.validees("comptes_bancaires")
    ouverte = next(
        (c for c in agent.comptes_bancaires.all() if not c.retire and c not in valides), None
    )
    compte = agent.compte_bancaire_au(jour)
    attente = ouverte is not None and ouverte.operation.statut in EN_COURS
    if compte is None:
        suivant = min(valides, key=lambda c: c.date_effet, default=None)
        if suivant is not None:
            p.motif, p.detail = Motif.A_VENIR, f"à partir du {fr(suivant.date_effet)}"
        elif ouverte is not None:
            p.motif = Motif.EN_VALIDATION if attente else Motif.REJETE
        else:
            p.motif = Motif.SANS_COMPTE
        return p
    banque = compte.banque
    if compte.pk in retournes:
        p.motif = Motif.RETOUR
        p.detail = (
            "un nouveau compte attend sa validation" if attente
            else "enregistrez un nouveau compte"
        )  # fmt: skip
    elif ferme_le(banque, jour):
        p.motif, p.detail = Motif.BANQUE_FERMEE, banque.nom
    else:
        p.compte = compte
        if attente:
            p.avis = (
                f"Un autre compte attend sa validation : {ouverte.banque.code}, à partir du "
                f"{fr(ouverte.date_effet)}."
            )
    return p


def _heritiers(sortie: Sortie) -> str:
    noms = [f"{a['nom']} ({a['lien'].lower()})" for a in ayants_droit(sortie)]
    return ", ".join(noms) or "aucun dépendant enregistré au jour du décès"


def lire(cloture: CloturePaie, jour: date | None = None) -> Virements:
    """Who is paid already, who can be, and who cannot (D9 to D13)."""
    v = Virements(jour or timezone.localdate())
    bulletins = list(
        BulletinPaie.objects.filter(cloture=cloture).defer("detail").order_by("nom", "matricule")
    )
    payes = set(
        LigneVirement.objects.filter(bulletin__cloture=cloture, retour_le=None).values_list(
            "bulletin_id", flat=True
        )
    )
    restants = []
    for b in bulletins:
        v.total += b.net
        v.agents += 1
        if b.pk in payes:
            v.vire += b.net
            v.vires += 1
        elif b.net == 0:
            v.nuls += 1
        else:
            restants.append(b)
    ids = {b.agent_id for b in restants}
    agents = Agent.objects.prefetch_related(
        "comptes_bancaires__banque", "comptes_bancaires__operation"
    ).in_bulk(ids)
    # Whatever the month: an account that sent a transfer back gets no other (D17).
    retournes = set(
        LigneVirement.objects.filter(compte__agent__in=ids)
        .exclude(retour_le=None)
        .values_list("compte_id", flat=True)
    )
    deces = {
        s.agent_id: s
        for s in Sortie.objects.filter(VALIDEE, agent__in=ids, motif__deces=True).select_related(
            "motif"
        )
    }
    for b in restants:
        if sortie := deces.get(b.agent_id):
            v.ecartes.append(Paiement(b, motif=Motif.DECES, detail=_heritiers(sortie)))
            continue
        p = _destination(b, agents[b.agent_id], retournes, v.jour)
        (v.a_payer if p.compte else v.ecartes).append(p)
    return v


def par_banque(paiements: Iterable[Paiement]) -> list[tuple]:
    """(bank, its payments), by code."""
    groupes = defaultdict(list)
    for p in paiements:
        groupes[p.compte.banque].append(p)
    return sorted(groupes.items(), key=lambda groupe: groupe[0].code)


def _verrouiller(periode_id: int) -> PeriodePaie:
    """One order or return at a time per month."""
    return PeriodePaie.objects.select_for_update().get(pk=periode_id)


@transaction.atomic
def creer(periode: PeriodePaie, attendu: tuple[int, Decimal], auteur) -> OrdreVirement:
    """Pay everyone who can be. `attendu` is what the author read: the number of agents and the
    amount; anything else is refused (D8)."""
    periode = _verrouiller(periode.pk)
    if raison := empechement(periode):
        raise ValidationError({"mois": [raison]})
    cloture = periode.cloture
    v = lire(cloture)
    if not v.a_payer:
        raise ValidationError(PERSONNE)
    montant = somme(v.a_payer)
    if attendu != (len(v.a_payer), montant):
        raise ValidationError(A_CHANGE)
    qui = {"cree_par": auteur, "modifie_par": auteur}
    ordre = OrdreVirement(
        cloture=cloture, numero=cloture.ordres.count() + 1, jour=v.jour,
        agents=len(v.a_payer), montant=montant, **qui,
    )  # fmt: skip
    ordre.save()
    LigneVirement.objects.bulk_create([
        LigneVirement(
            ordre=ordre, bulletin=p.bulletin, matricule=p.bulletin.matricule, nom=p.bulletin.nom,
            compte=p.compte, banque=p.compte.banque, banque_code=p.compte.banque.code,
            banque_nom=p.compte.banque.nom, numero_compte=p.compte.numero,
            montant=p.bulletin.net, **qui,
        )
        for p in v.a_payer
    ])  # fmt: skip
    return ordre


def _ligne(ligne: LigneVirement) -> LigneVirement:
    _verrouiller(ligne.ordre.cloture.periode_id)
    return LigneVirement.objects.select_related("ordre__cloture__periode").get(pk=ligne.pk)


def _marquer(ligne: LigneVirement, motif: str, quand, auteur) -> LigneVirement:
    ligne.retour_motif, ligne.retour_le = motif, quand
    ligne.retour_par = auteur if quand else None
    ligne.modifie_par = auteur
    ligne.save(update_fields=["retour_motif", "retour_le", "retour_par"])
    return ligne


@transaction.atomic
def signaler_retour(ligne: LigneVirement, motif: str, auteur) -> LigneVirement:
    """The bank sent the money back: the agent is to be paid again (D17)."""
    ligne = _ligne(ligne)
    motif = " ".join(str(motif or "").split())
    if len(motif) < MINIMUM:
        raise ValidationError({"motif": [TROP_COURT]})
    if len(motif) > MAXIMUM:
        raise ValidationError({"motif": [TROP_LONG]})
    if ligne.retour_le is not None:
        raise ValidationError(DEJA_RETOURNE)
    return _marquer(ligne, motif, timezone.now(), auteur)


@transaction.atomic
def annuler_retour(ligne: LigneVirement, auteur) -> LigneVirement:
    """Marked by mistake: the agent was paid after all."""
    ligne = _ligne(ligne)
    if ligne.retour_le is None:
        raise ValidationError(PAS_RETOURNE)
    if LigneVirement.objects.filter(bulletin=ligne.bulletin_id, retour_le=None).exists():
        raise ValidationError(PAYE_DEPUIS)
    return _marquer(ligne, "", None, auteur)
