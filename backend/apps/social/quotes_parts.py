"""The part of the care left to the agents, and its transfer to a month's pay (agent share D7 to
D13, specs/2026-12-28-exclusions-agent-share). What it returns names no care, patient nor
provider: Rémunération reads it."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Sum

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import Agent
from apps.agents.service import JoursDeService
from apps.paie import saisies
from apps.paie.models import ModeCalcul, NatureRubrique, PeriodePaie, RubriquePaie, SaisiePaie
from apps.paie.prestation import presences
from apps.validations.models import StatutOperation

from .consommation import bons_de, rattachees
from .controle import nombre
from .models import Devise, EtatFacture, FactureSoins, LigneFacture, QuotePart

VERROU = 0x53795248_0711  # pg_advisory_xact_lock key
CENTIME = Decimal("0.01")
RIEN = "Aucune quote-part ne peut être reprise ce mois-ci."
RETENUE = "Choisissez une retenue qui se saisit en montant."
TAUX_REQUIS = "Indiquez le taux du jour : des quotes-parts sont en CDF."
TAUX_BORNES = "Indiquez combien de CDF vaut un dollar, entre 100 et 100 000."


@dataclass
class Due:
    """What an agent owes on the invoices not yet taken."""

    agent: Agent
    factures: list[tuple[FactureSoins, Decimal]] = field(default_factory=list)

    def montant(self, devise: str) -> Decimal:
        return sum((m for f, m in self.factures if f.devise == devise), Decimal(0))


def dues() -> list[Due]:
    """By agent, in the order of their names (D9, D11)."""
    factures = {
        f.pk: f
        for f in FactureSoins.objects.filter(
            etat=EtatFacture.SAISIE, operation__statut=StatutOperation.VALIDEE,
            quote_part__isnull=False,
        )
    }  # fmt: skip
    if not factures:
        return []
    lignes = list(
        LigneFacture.objects.filter(rattachees(), facture__in=factures, retiree=False, retenu__gt=0)
        .order_by()
        .values("facture", "numero_bon")
        .annotate(admis=Sum("retenu"))
    )
    bons = bons_de(ligne["numero_bon"] for ligne in lignes)
    admis: dict[tuple[int, int], Decimal] = defaultdict(Decimal)
    for ligne in lignes:
        if bon := bons.get(ligne["numero_bon"]):
            admis[ligne["facture"], bon.agent_id] += ligne["admis"]
    prises = set(
        QuotePart.objects.filter(saisie__isnull=False).values_list("facture_id", "agent_id")
    )
    agents = Agent.objects.in_bulk({agent for _, agent in admis})
    trouvees: dict[int, Due] = {}
    for cle in sorted(admis.keys() - prises):
        facture = factures[cle[0]]
        part = (admis[cle] * facture.quote_part / 100).quantize(CENTIME, ROUND_HALF_UP)
        if part:
            due = trouvees.setdefault(cle[1], Due(agents[cle[1]]))
            due.factures.append((facture, part))
    return sorted(trouvees.values(), key=lambda d: (d.agent.nom, d.agent.postnom, d.agent.pk))


def absents(mois: date, agents: Iterable[int]) -> set[int]:
    """Those without a day of service in the month (D13)."""
    agents = list(agents)
    service = JoursDeService(mois, fin_du_mois(mois), agents)
    _, presents = presences(mois, service)
    return set(agents) - set(presents)


def retenues(mois: date) -> list[RubriquePaie]:
    """The items an entry of a share can go under (D10)."""
    return list(
        RubriquePaie.objects.ouvertes(mois).filter(
            nature=NatureRubrique.RETENUE, mode_calcul=ModeCalcul.MONTANT_SAISI
        )
    )


@dataclass
class Reprise:
    saisies: list[SaisiePaie]
    # Left for later, with the reason of each (D13).
    absents: list[Agent]
    deja: list[Agent]


@transaction.atomic
def reprendre(
    periode: PeriodePaie, rubrique: RubriquePaie, taux: Decimal | None, auteur
) -> Reprise:
    """One entry by agent, for all the shares not yet taken. Two calls never take one twice."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    if rubrique.pk not in {r.pk for r in retenues(periode.mois)}:
        raise ValidationError({"rubrique": [RETENUE]})
    lues = dues()
    sans_service = absents(periode.mois, [d.agent.pk for d in lues])
    occupes = set(
        SaisiePaie.objects.filter(periode=periode, rubrique=rubrique).values_list(
            "agent_id", flat=True
        )
    )
    faite = Reprise(
        [],
        [d.agent for d in lues if d.agent.pk in sans_service],
        [d.agent for d in lues if d.agent.pk in occupes - sans_service],
    )
    prenables = [d for d in lues if d.agent.pk not in sans_service | occupes]
    if any(d.montant(Devise.CDF) for d in prenables):
        if taux is None:
            raise ValidationError({"taux": [TAUX_REQUIS]})
        if not 100 <= taux <= 100_000:
            raise ValidationError({"taux": [TAUX_BORNES]})
    for due in prenables:
        montant, francs = due.montant(Devise.USD), due.montant(Devise.CDF)
        if francs:
            montant += (francs / taux).quantize(CENTIME, ROUND_HALF_UP)
        if not montant:
            continue
        data = {"montant": montant, "motif": _motif(due, taux if francs else None)}
        [saisie] = saisies.enregistrer(periode, rubrique, [due.agent], data, auteur)
        faite.saisies.append(saisie)
        for facture, part in due.factures:
            quote = QuotePart.objects.filter(facture=facture, agent=due.agent).first()
            quote = quote or QuotePart(facture=facture, agent=due.agent, cree_par=auteur)
            quote.montant, quote.saisie, quote.modifie_par = part, saisie, auteur
            quote.save()
    if not faite.saisies:
        raise ValidationError(RIEN)
    return faite


def _motif(due: Due, taux: Decimal | None) -> str:
    mois = sorted({f.mois for f, _ in due.factures})
    periode = f"factures de {mois[0]:%m/%Y}"
    if len(mois) > 1:
        periode += f" à {mois[-1]:%m/%Y}"
    change = f", 1 USD = {nombre(taux)} CDF" if taux else ""
    return f"Quote-part des soins, {periode}{change}"
