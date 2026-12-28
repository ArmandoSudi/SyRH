"""Who may receive a care voucher, until when, and its issue (specs/2026-12-23-care-vouchers).

- refus() gives the reason a voucher is refused on a day, or "" (D6 to D10). It asks the agent's
  record and the provider's agreement, and has no rule of its own.
- couverture() lists who the form offers, with the same reasons for the others (D24).
- fin_de_validite() is the last day, brought back to the end of a right already known (D13).
- emettre() issues an ordinary voucher. saisir_urgence() enters an emergency's, submitted at once,
  and corriger_urgence() a rejected one, submitted again (D14 to D16). They are the only writers.
- BonDeSoins.objects.emis() reads the vouchers that count (D18).
- imprimer() records a print and gives its PDF; verifier() finds the voucher of a code read on a
  paper (specs/2026-12-27-voucher-printing, whose decisions are named P1 to P24 here).
- utiliser(), retirer_utilisation() and annuler() write what becomes of it; a_revoir() lists the
  vouchers whose right has ended since (specs/2026-12-28-voucher-lifecycle, named C1 to C15 here).
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.dependants import date_limite, limite_au
from apps.agents.durees import avec_anciennete, avec_famille
from apps.agents.models import Agent, Conjoint, Enfant, StatutAgent, fin_au, fin_de, validee
from apps.referentiels.models import Cle, Parametre, ParametreManquant, fr
from apps.validations import services
from apps.validations.models import BONS_URGENCE, Operation, StatutOperation, TypeOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import bon_pdf, exclusions
from .models import (
    ALPHABET_CODE,
    DEJA_ANNULE,
    DEJA_UTILISE,
    MOTIF_ANNULATION,
    PAS_SON_DEPENDANT,
    AnnulationBon,
    BonDeSoins,
    ImpressionBon,
    Lien,
    Prestataire,
    StatutBon,
    TypeSoin,
    UtilisationBon,
    tirer_code,
)  # fmt: skip

VERROU = 0x53795248_0703  # pg_advisory_xact_lock key: "SyRH" + 7.3
UN_JOUR = timedelta(days=1)
MOTIF_OBLIGATOIRE = "Indiquez le motif de l'urgence."
JOUR_OBLIGATOIRE = "Indiquez le jour des soins."
JOUR_FUTUR = "Le jour des soins ne peut pas suivre l'enregistrement du bon."
PAS_REJETE = "Seul un bon d'urgence rejeté se corrige."
AUTEUR_SEUL = "Seul l'auteur de ce bon peut le corriger."
TYPE_SOIN_FERME = "Ce type de soin n'est plus proposé."
EN_ATTENTE = "Ce bon d'urgence n'est pas encore validé : il ne s'imprime pas."
REJETE = "Ce bon d'urgence est rejeté : il ne s'imprime pas."
CODE_FORME = (
    "Un code compte huit lettres ou chiffres, comme K7QF-2M9X. Il n'a jamais les caractères "
    "0, O, 1, I, L et U."
)
CODE_INCONNU = "Aucun bon ne porte ce code."
CODE_SANS_VALEUR = "Le bon d'urgence qui porte ce code n'est pas validé : il ne vaut rien."
ANNULE = "Ce bon est annulé : il ne s'imprime plus."
JOUR_UTILISATION = "Indiquez un jour entre le {debut} et le {fin}."
URGENCE_UTILISEE = "Un bon d'urgence porte déjà le jour des soins."
PAS_UTILISE = "Ce bon n'est pas marqué utilisé."
ANNULER_UTILISE = "Ce bon est utilisé. Si c'est une erreur, retirez d'abord l'utilisation."
DEJA_FACTURE = (
    "Un prestataire a facturé ce bon. Si c'est une erreur, corrigez d'abord la ligne de la facture."
)
ANNULER_ATTENTE = "Ce bon d'urgence n'est pas validé : il ne compte pas, rien n'est à annuler."
ANNULER_URGENCE = "Seul le chef de service peut annuler un bon d'urgence validé."

Dependant = Conjoint | Enfant


def charger(agent_id: int) -> Agent:
    """The agent with all that the rules read."""
    return exclusions.avec_exclusions(avec_famille(avec_anciennete(Agent.objects.all()))).get(
        pk=agent_id
    )


# Who may receive a voucher. The messages read as well for a day to come: they also say why a
# voucher ends early.


def refus_agent(agent: Agent, jour: date) -> str:
    """Why the agent is not covered on a day, nor their dependants, or "" (D6)."""
    statut = agent.statut_au(jour)
    if statut == StatutAgent.ACTIF:
        return ""
    if statut == StatutAgent.SORTI:
        return f"Dernier jour de service de l'agent : {fr(agent.sortie_au(jour).date_sortie)}."
    suspension = agent.suspension_au(jour)
    if suspension is not None:
        genre = "détachement" if statut == StatutAgent.DETACHE else "disponibilité"
        return (
            f"Agent en {genre} à partir du {fr(suspension.date_debut)} : ni l'agent ni ses "
            "dépendants ne sont couverts."
        )
    if statut == StatutAgent.EN_VALIDATION:
        return "L'engagement de l'agent n'est pas encore validé."
    return f"Aucun contrat de l'agent n'est en vigueur le {fr(jour)}."


def refus_dependant(agent: Agent, dependant: Dependant, jour: date) -> str:
    """Why a dependant is not covered on a day, the agent being so, or "" (D7)."""
    if isinstance(dependant, Conjoint):
        epouse = agent.conjoint_a_charge(jour)
        couvert, debut = epouse is not None and epouse.pk == dependant.pk, dependant.date_mariage
    else:
        couvert = any(e.pk == dependant.pk for e in agent.enfants_a_charge(jour))
        debut = dependant.date_naissance
    if couvert:
        return ""
    if not validee(dependant):
        return "Ce dépendant n'est pas encore validé."
    if fin_au(dependant, jour):
        return f"Fin de la qualité de dépendant : {fr(fin_de(dependant).date_fin)}."
    if jour < debut:
        return f"Dépendant à partir du {fr(debut)} seulement."
    if isinstance(dependant, Enfant):
        limite = limite_au(jour)
        return f"Limite de {limite} ans atteinte le {fr(date_limite(debut, limite))}."
    return "Cette personne n'est pas à la charge de l'agent."


def refus_beneficiaire(agent: Agent, dependant: Dependant | None, jour: date) -> str:
    raison = refus_agent(agent, jour)
    if not raison and dependant is not None:
        raison = refus_dependant(agent, dependant, jour)
    return raison or exclusions.refus(agent, dependant, jour)


def refus_prestataire(prestataire: Prestataire, jour: date) -> str:
    """D8."""
    if prestataire.convention_au(jour) is not None:
        return ""
    return f"{prestataire.nom} : aucune convention en vigueur le {fr(jour)}."


def refus(
    agent: Agent, dependant: Dependant | None, prestataire: Prestataire, jour: date
) -> dict[str, list[str]]:
    """The reasons by field, empty when the voucher is accepted."""
    raisons = {
        "beneficiaire": refus_beneficiaire(agent, dependant, jour),
        "prestataire": refus_prestataire(prestataire, jour),
    }
    return {champ: [raison] for champ, raison in raisons.items() if raison}


@dataclass
class Personne:
    """The agent or a dependant, and why they are not covered."""

    lien: Lien
    id: int
    nom: str
    naissance: date
    refus: str


@dataclass
class Couverture:
    refus: str
    personnes: list[Personne] = field(default_factory=list)


def couverture(agent: Agent, jour: date) -> Couverture:
    """The agent, then their wives and children, each with the reason of a refusal (D10, D24)."""
    raison = refus_agent(agent, jour)
    personnes = [Personne(Lien.AGENT, agent.pk, nom_agent(agent), agent.date_naissance,
                          refus_beneficiaire(agent, None, jour))]  # fmt: skip
    for lien, relation in ((Lien.CONJOINT, "conjoints"), (Lien.ENFANT, "enfants")):
        dependants = sorted(getattr(agent, relation).all(), key=lambda d: (d.date_naissance, d.pk))
        personnes += [
            Personne(lien, d.pk, nom_agent(d), d.date_naissance,
                     refus_beneficiaire(agent, d, jour))
            for d in dependants
        ]  # fmt: skip
    return Couverture(raison, personnes)


# Until when.


@dataclass
class Validite:
    fin: date
    # Why it is shorter than the parameter's days, or "" (D13).
    raison: str


def fin_de_validite(
    agent: Agent, dependant: Dependant | None, prestataire: Prestataire, jour: date
) -> Validite:
    """The last day of a voucher issued on a day it is accepted (D12, D13). A right can only end on
    a date already in the records: those days alone are looked at, with the rules of refus(), so
    that a contract or an agreement renewed the next day goes on."""
    try:
        jours = Parametre.valeur_au(Cle.VALIDITE_BON, jour)
    except ParametreManquant as error:
        raise ValidationError(str(error)) from error
    fin = jour + timedelta(days=jours - 1)

    fins = [c.date_fin for c in agent.validees("contrats")]
    fins += [c.date_fin for c in prestataire.conventions.all()]
    sortie = getattr(agent, "sortie", None)
    if sortie is not None and validee(sortie):
        fins.append(sortie.date_sortie)
    ruptures = {f + UN_JOUR for f in fins if f is not None}
    ruptures |= {s.date_debut for s in agent.validees("suspensions")}
    ruptures |= {e.date_debut for e in exclusions.de(agent, dependant)}
    if dependant is not None:
        terme = fin_de(dependant)
        if terme is not None and validee(terme):
            ruptures.add(terme.date_fin)
    if isinstance(dependant, Enfant):
        ruptures.add(date_limite(dependant.date_naissance, limite_au(jour)))
    ruptures.discard(None)

    for rupture in sorted(r for r in ruptures if jour < r <= fin):
        raisons = refus(agent, dependant, prestataire, rupture)
        if raisons:
            return Validite(rupture - UN_JOUR, next(iter(raisons.values()))[0])
    return Validite(fin, "")


# The issue.


def _numeroter(bon: BonDeSoins) -> None:
    """The next number of the year, and a code no other voucher has; the lock is held until the
    transaction ends (D2)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    bon.annee = bon.date_emission.year
    dernier = BonDeSoins.objects.filter(annee=bon.annee).aggregate(rang=Max("rang"))["rang"]
    bon.rang = (dernier or 0) + 1
    bon.numero = f"BS/{bon.annee % 100:02d}/{bon.rang:05d}"
    while BonDeSoins.objects.filter(code=bon.code).exists():  # P1
        bon.code = tirer_code()


def _garder_les_noms(bon: BonDeSoins) -> None:
    """D4."""
    beneficiaire = bon.dependant or bon.agent
    bon.agent_matricule = bon.agent.matricule
    bon.agent_nom = nom_agent(bon.agent)
    bon.beneficiaire_nom = nom_agent(beneficiaire)
    bon.beneficiaire_naissance = beneficiaire.date_naissance
    bon.prestataire_nom = bon.prestataire.nom
    bon.type_soin_nom = bon.type_soin.nom


def dependant_de(agent: Agent, dependant: Dependant | None) -> Dependant | None:
    """The dependant among those loaded with the agent."""
    if dependant is None:
        return None
    relation = agent.conjoints if isinstance(dependant, Conjoint) else agent.enfants
    trouve = next((d for d in relation.all() if d.pk == dependant.pk), None)
    if trouve is None:
        raise ValidationError({"beneficiaire": [PAS_SON_DEPENDANT]})
    return trouve


def _remplir(bon: BonDeSoins, agent, dependant, prestataire, type_soin, jour: date) -> dict:
    """Who, where and for what, with the names. Returns the refusals on the day (D9)."""
    agent = charger(agent.pk)
    dependant = dependant_de(agent, dependant)
    erreurs = refus(agent, dependant, prestataire, jour)
    # A type closed since stays on the voucher being corrected.
    if not type_soin.propose and bon.type_soin_id != type_soin.pk:
        erreurs["type_soin"] = [TYPE_SOIN_FERME]
    bon.agent, bon.prestataire, bon.type_soin = agent, prestataire, type_soin
    bon.conjoint = dependant if isinstance(dependant, Conjoint) else None
    bon.enfant = dependant if isinstance(dependant, Enfant) else None
    _garder_les_noms(bon)
    return erreurs


@transaction.atomic
def emettre(
    agent: Agent,
    dependant: Dependant | None,
    prestataire: Prestataire,
    type_soin: TypeSoin,
    auteur,
    jour: date | None = None,
) -> BonDeSoins:
    """An ordinary voucher, issued at once (D17)."""
    jour = jour or timezone.localdate()
    bon = BonDeSoins(date_emission=jour, cree_par=auteur, modifie_par=auteur)
    if erreurs := _remplir(bon, agent, dependant, prestataire, type_soin, jour):
        raise ValidationError(erreurs)
    bon.date_fin = fin_de_validite(bon.agent, bon.dependant, prestataire, jour).fin
    _numeroter(bon)
    bon.full_clean()
    bon.save()
    return bon


# The emergency.


def _remplir_urgence(bon: BonDeSoins, date_soins: date | None, motif: str, **qui) -> None:
    motif = " ".join((motif or "").split())
    erreurs = {}
    if not motif:
        erreurs["motif"] = [MOTIF_OBLIGATOIRE]
    if date_soins is None:
        erreurs["date_soins"] = [JOUR_OBLIGATOIRE]
    elif date_soins > bon.date_emission:
        erreurs["date_soins"] = [JOUR_FUTUR]
    else:
        erreurs |= _remplir(bon, jour=date_soins, **qui)
    if erreurs:
        raise ValidationError(erreurs)
    bon.date_soins = bon.date_fin = date_soins
    bon.motif = motif


@transaction.atomic
def saisir_urgence(auteur, date_soins: date | None, motif: str, **qui) -> BonDeSoins:
    """A voucher for care already given, submitted to the author's superior (D14, D15). `qui`:
    agent, dependant, prestataire, type_soin."""
    bon = BonDeSoins(
        urgence=True, date_emission=timezone.localdate(), cree_par=auteur, modifie_par=auteur
    )
    _remplir_urgence(bon, date_soins, motif, **qui)
    bon.operation = Operation.objects.create(
        type_operation=TypeOperation.BON_URGENCE, agent=bon.agent, auteur=auteur,
        cree_par=auteur, modifie_par=auteur,
    )  # fmt: skip
    _numeroter(bon)
    bon.full_clean()
    bon.save()
    bon.operation = services.soumettre(bon.operation, auteur)
    return bon


@transaction.atomic
def corriger_urgence(
    bon: BonDeSoins, auteur, date_soins: date | None, motif: str, **qui
) -> BonDeSoins:
    """Its author corrects a rejected emergency, which submits it again under its number (D16)."""
    if bon.operation_id is None:
        raise ValidationError(PAS_REJETE)
    operation = Operation.objects.select_for_update().get(pk=bon.operation_id)
    bon = BonDeSoins.objects.get(pk=bon.pk)
    if operation.statut != StatutOperation.REJETEE:
        raise ValidationError(PAS_REJETE)
    if operation.auteur_id != auteur.pk:
        raise ValidationError(AUTEUR_SEUL)
    _remplir_urgence(bon, date_soins, motif, **qui)
    bon.modifie_par = auteur
    bon.full_clean()
    bon.save()
    if operation.agent_id != bon.agent_id:
        operation.agent, operation.modifie_par = bon.agent, auteur
        operation.save()
    bon.operation = services.soumettre(operation, auteur)
    return bon


def verifier_bon(operation: Operation) -> list[str]:
    """What stops an emergency at its submission, validation and approval: the rules, on the day
    of the care, as the records now stand (D16)."""
    if operation.type_operation not in BONS_URGENCE:
        return []
    bon = operation.bon_de_soins
    agent = charger(bon.agent_id)
    raisons = refus(agent, dependant_de(agent, bon.dependant), bon.prestataire, bon.date_soins)
    return [raison for liste in raisons.values() for raison in liste]


def pour_validations(operations) -> dict[int, dict]:
    """By operation, the voucher « Validations » shows to who may read it (D20)."""
    return {
        op.pk: {
            "id": bon.pk,
            "numero": bon.numero,
            "beneficiaire": bon.beneficiaire_nom,
            "lien_libelle": bon.lien.label,
            "prestataire": bon.prestataire_nom,
            "type_soin": bon.type_soin_nom,
            "date_soins": bon.date_soins,
            "motif": bon.motif,
        }
        for op in operations
        if op.type_operation in BONS_URGENCE
        for bon in [op.bon_de_soins]
    }


# The paper.


@transaction.atomic
def imprimer(bon: BonDeSoins, auteur) -> tuple[ImpressionBon, bytes]:
    """Record a print, then give its page (P10 to P12). The voucher is locked, so that two prints
    asked at once have two ranks."""
    bon = BonDeSoins.objects.select_for_update().get(pk=bon.pk)
    if not BonDeSoins.objects.emis().filter(pk=bon.pk).exists():
        rejete = bon.operation.statut == StatutOperation.REJETEE
        raise ValidationError(REJETE if rejete else EN_ATTENTE)
    if AnnulationBon.objects.filter(bon=bon).exists():  # C8
        raise ValidationError(ANNULE)
    dernier = bon.impressions.aggregate(rang=Max("rang"))["rang"] or 0
    impression = ImpressionBon(bon=bon, rang=dernier + 1, cree_par=auteur, modifie_par=auteur)
    impression.save()
    return impression, bon_pdf.produire(
        bon_pdf.Bon(
            numero=bon.numero,
            code=bon.code,
            beneficiaire=bon.beneficiaire_nom,
            lien=bon.lien.label,
            naissance=bon.beneficiaire_naissance,
            agent=bon.agent_nom,
            matricule=bon.agent_matricule,
            prestataire=bon.prestataire_nom,
            type_soin=bon.type_soin_nom,
            date_emission=bon.date_emission,
            date_fin=bon.date_fin,
            emetteur=nom_utilisateur(bon.cree_par) or "",
            imprime_le=timezone.localdate(),
            duplicata=dernier,
            date_soins=bon.date_soins,
        )
    )


def verifier_code(saisie: str) -> BonDeSoins:
    """The voucher of a code scanned or typed, whatever the case, the spaces and the hyphen
    (P14 to P17). Writes nothing."""
    code = "".join(c for c in saisie.upper() if c.isalnum())
    if len(code) != 8 or not set(code) <= set(ALPHABET_CODE):
        raise ValidationError({"code": [CODE_FORME]})
    bon = BonDeSoins.objects.filter(code=code).first()
    if bon is None:
        raise ValidationError({"code": [CODE_INCONNU]})
    if not BonDeSoins.objects.emis().filter(pk=bon.pk).exists():
        raise ValidationError({"code": [CODE_SANS_VALEUR]})
    return bon


# What becomes of it.


def _verrouiller(bon: BonDeSoins) -> tuple[BonDeSoins, str]:
    """The voucher, locked, and its status today."""
    BonDeSoins.objects.select_for_update().get(pk=bon.pk)
    bon = BonDeSoins.objects.avec_statut(timezone.localdate()).get(pk=bon.pk)
    return bon, bon.statut


@transaction.atomic
def utiliser(bon: BonDeSoins, date_soins: date | None, auteur) -> UtilisationBon:
    """The day the voucher was used, also when it is learnt after its last day (C4)."""
    bon, statut = _verrouiller(bon)
    if bon.urgence:
        raise ValidationError(URGENCE_UTILISEE)
    if statut == StatutBon.ANNULE:
        raise ValidationError(DEJA_ANNULE)
    if statut == StatutBon.UTILISE:
        raise ValidationError(DEJA_UTILISE)
    if statut == StatutBon.FACTURE:
        raise ValidationError(DEJA_FACTURE)
    fin = min(bon.date_fin, timezone.localdate())
    if date_soins is None or not bon.date_emission <= date_soins <= fin:
        message = JOUR_UTILISATION.format(debut=fr(bon.date_emission), fin=fr(fin))
        raise ValidationError({"date_soins": [message]})
    utilisation = UtilisationBon(
        bon=bon, date_soins=date_soins, cree_par=auteur, modifie_par=auteur
    )
    utilisation.save()
    return utilisation


@transaction.atomic
def retirer_utilisation(bon: BonDeSoins, auteur) -> None:
    """A mark made by mistake (C5)."""
    bon, _ = _verrouiller(bon)
    utilisation = bon.utilisations.filter(retiree=False).first()
    if utilisation is None:
        raise ValidationError(PAS_UTILISE)
    utilisation.retiree, utilisation.modifie_par = True, auteur
    utilisation.save()


@transaction.atomic
def annuler(bon: BonDeSoins, motif: str, auteur) -> AnnulationBon:
    """For good. An emergency's undoes a validation: the chef's own right (C6, C7)."""
    bon, statut = _verrouiller(bon)
    if statut == "":
        raise ValidationError(ANNULER_ATTENTE)
    if statut == StatutBon.ANNULE:
        raise ValidationError(DEJA_ANNULE)
    if statut == StatutBon.FACTURE:
        raise ValidationError(DEJA_FACTURE)
    if bon.urgence and not auteur.has_perm("social.annuler_urgence"):
        raise PermissionDenied(ANNULER_URGENCE)
    if statut == StatutBon.UTILISE and not bon.urgence:
        raise ValidationError(ANNULER_UTILISE)
    motif = " ".join((motif or "").split())
    if not motif:
        raise ValidationError({"motif": [MOTIF_ANNULATION]})
    annulation = AnnulationBon(bon=bon, motif=motif, cree_par=auteur, modifie_par=auteur)
    annulation.full_clean()
    annulation.save()
    return annulation


def a_revoir(jour: date | None = None, bon: BonDeSoins | None = None) -> dict[int, str]:
    """The vouchers still « Émis » whose beneficiary or provider is no longer covered, with the
    reason: Social decides, SyRH cancels nothing by itself (C10). `bon` looks at that one only."""
    jour = jour or timezone.localdate()
    regardes = BonDeSoins.objects.filter(pk=bon.pk) if bon else BonDeSoins.objects.all()
    ouverts = list(
        regardes.avec_statut(jour)
        .filter(statut=StatutBon.EMIS)
        .select_related("conjoint", "enfant", "prestataire")
        .prefetch_related("prestataire__conventions")
    )
    agents = exclusions.avec_exclusions(avec_famille(avec_anciennete(Agent.objects.all()))).in_bulk(
        {b.agent_id for b in ouverts}
    )
    trouves = {}
    for bon in ouverts:
        agent = agents[bon.agent_id]
        raisons = refus(agent, dependant_de(agent, bon.dependant), bon.prestataire, jour)
        if raisons:
            trouves[bon.pk] = " ".join(r for liste in raisons.values() for r in liste)
    return trouves
