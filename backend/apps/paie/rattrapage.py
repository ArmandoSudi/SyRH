"""The CNSS of the months paid while an agent's affiliation was pending, withheld once it is done
(payroll run D15 to D20, specs/2026-12-16-payroll-run)."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import F, Q

from apps.validations.models import StatutOperation

from .cotisations import arrondi
from .models import LigneBulletin, RubriquePaie


@dataclass(frozen=True)
class Rattrapage:
    """The CNSS of one past month, at the base and the rate saved then (D17)."""

    rubrique: RubriquePaie
    mois: date
    base: Decimal
    taux: Decimal
    montant: Decimal


def a_rattraper(mois: date, agents: Iterable[int]) -> dict[int, list[Rattrapage]]:
    """By agent, the closed months before `mois` whose CNSS was pending and which no closed month
    has caught up, oldest first (D15). A rejected month counts for nothing. A month adjusted while
    the affiliation was still pending is caught up on its new base (retroactive adjustments D9)."""
    lignes = (
        LigneBulletin.objects.filter(
            Q(en_attente=True) | Q(mois__isnull=False, rappel__isnull=True),
            bulletin__agent_id__in=agents,
            bulletin__cloture__operation__statut=StatutOperation.VALIDEE,
            bulletin__cloture__periode__mois__lt=mois,
        )
        .annotate(agent=F("bulletin__agent_id"), paye=F("bulletin__cloture__periode__mois"))
        .select_related("rubrique")
        .order_by("paye", "pk")
    )
    attentes: dict[int, dict[date, Rattrapage]] = defaultdict(dict)
    for ligne in lignes:
        concerne = ligne.mois or ligne.paye
        attentes[ligne.agent].pop(concerne, None)
        montant = arrondi(ligne.base * ligne.taux / 100) if ligne.en_attente else 0
        if montant:
            attentes[ligne.agent][concerne] = Rattrapage(
                ligne.rubrique, concerne, ligne.base, ligne.taux, montant
            )
    return {
        agent: [siens[concerne] for concerne in sorted(siens)]
        for agent, siens in attentes.items()
        if siens
    }


def repartir(dus: list[Rattrapage], net: Decimal) -> tuple[list[Rattrapage], list[Rattrapage]]:
    """What this pay withholds and what waits for the next: whole months, the oldest first, as
    long as they fit in the net pay (D19)."""
    for n, rattrapage in enumerate(dus):
        net -= rattrapage.montant
        if net < 0:
            return dus[:n], dus[n:]
    return dus, []
