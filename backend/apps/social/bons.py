"""Who may receive a care voucher, until when, and its issue (specs/2026-12-23-care-vouchers).

- refus() gives the reason a voucher is refused on a day, or "" (D6 to D10). It asks the agent's
  record and the provider's agreement, and has no rule of its own.
- couverture() lists who the form offers, with the same reasons for the others (D24).
- fin_de_validite() is the last day, brought back to the end of a right already known (D13).
- emettre() is the only writer.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.dependants import date_limite, limite_au
from apps.agents.durees import avec_anciennete, avec_famille
from apps.agents.models import Agent, Conjoint, Enfant, StatutAgent, fin_au, fin_de, validee
from apps.referentiels.models import Cle, Parametre, ParametreManquant, fr
from apps.validations.serializers import nom_agent

from .models import PAS_SON_DEPENDANT, BonDeSoins, Lien, Prestataire, TypeSoin

VERROU = 0x53795248_0703  # pg_advisory_xact_lock key: "SyRH" + 7.3
UN_JOUR = timedelta(days=1)
TYPE_SOIN_FERME = "Ce type de soin n'est plus proposé."

Dependant = Conjoint | Enfant


def charger(agent_id: int) -> Agent:
    """The agent with all that the rules read."""
    return avec_famille(avec_anciennete(Agent.objects.all())).get(pk=agent_id)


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
    if raison or dependant is None:
        return raison
    return refus_dependant(agent, dependant, jour)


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
    personnes = [Personne(Lien.AGENT, agent.pk, nom_agent(agent), agent.date_naissance, raison)]
    for lien, relation in ((Lien.CONJOINT, "conjoints"), (Lien.ENFANT, "enfants")):
        dependants = sorted(getattr(agent, relation).all(), key=lambda d: (d.date_naissance, d.pk))
        personnes += [
            Personne(lien, d.pk, nom_agent(d), d.date_naissance,
                     raison or refus_dependant(agent, d, jour))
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
    """The next number of the year; the lock is held until the transaction ends (D2)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    bon.annee = bon.date_emission.year
    dernier = BonDeSoins.objects.filter(annee=bon.annee).aggregate(rang=Max("rang"))["rang"]
    bon.rang = (dernier or 0) + 1
    bon.numero = f"BS/{bon.annee % 100:02d}/{bon.rang:05d}"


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
    agent = charger(agent.pk)
    dependant = dependant_de(agent, dependant)
    erreurs = refus(agent, dependant, prestataire, jour)
    if not type_soin.propose:
        erreurs["type_soin"] = [TYPE_SOIN_FERME]
    if erreurs:
        raise ValidationError(erreurs)
    bon = BonDeSoins(
        agent=agent,
        conjoint=dependant if isinstance(dependant, Conjoint) else None,
        enfant=dependant if isinstance(dependant, Enfant) else None,
        prestataire=prestataire,
        type_soin=type_soin,
        date_emission=jour,
        date_fin=fin_de_validite(agent, dependant, prestataire, jour).fin,
        cree_par=auteur,
        modifie_par=auteur,
    )
    _garder_les_noms(bon)
    _numeroter(bon)
    bon.full_clean()
    bon.save()
    return bon
