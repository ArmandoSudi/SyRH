"""The items Rémunération adds to the pay: an amount per grade, a rate, or an entry of the month
(typed items D1 to D25, specs/2026-12-15-typed-items). SyRH finds them by their mode: they have no
role, and no code depends on theirs.

The « Taux × base » deductions and employer shares stay in cotisations.py, where each agent has the
same lines; every other added item is an Element, which only the agents concerned have.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Q

from apps.agents.service import par_agent
from apps.referentiels.models import fr

from .carriere import parts_mensuelles
from .cotisations import Cotisation
from .models import NatureRubrique, RubriquePaie, SaisiePaie

RUBRIQUE_FERMEE = "La rubrique « {rubrique} » n'est plus ouverte au {jour} : retirez sa saisie."


@dataclass(frozen=True)
class Element:
    """One line of an added item. The fields that do not serve its mode are None."""

    rubrique: RubriquePaie
    montant: Decimal | None  # None: an employer share whose amount is not known yet (D24)
    # An amount per grade, over the days in a row that have the same one (D3, D4).
    du: date | None = None
    au: date | None = None
    jours: int | None = None
    mensuel: Decimal | None = None
    # A rate, in percent (D8 to D11).
    base: Decimal | None = None
    taux: Decimal | None = None

    # An entry of the month (D12, D14): an amount alone, or a quantity and its rate.
    quantite: Decimal | None = None
    taux_unitaire: Decimal | None = None
    motif: str = ""
    # A line of a final settlement: its days of leave are in `quantite` (final settlement D9).
    decompte: bool = False

    @classmethod
    def de_la_saisie(cls, saisie: SaisiePaie) -> "Element":
        return cls(
            saisie.rubrique,
            saisie.total,
            quantite=saisie.quantite,
            taux_unitaire=saisie.taux_unitaire,
            motif=saisie.motif,
        )

    @classmethod
    def du_taux(cls, ligne: Cotisation) -> "Element":
        return cls(ligne.rubrique, ligne.montant, base=ligne.base, taux=ligne.taux)


class Saisies:
    """The entries of the month starting on `mois`, read once for every agent."""

    def __init__(self, mois: date, agents: Iterable[int] | None = None):
        choix = Q() if agents is None else Q(agent_id__in=list(agents))
        self.mois = mois
        self._par_agent = par_agent(
            SaisiePaie.objects.filter(choix, periode__mois=mois)
            .select_related("rubrique", "agent")
            .order_by("rubrique__ordre", "rubrique__code")
        )

    def elements(self, agent_id: int) -> tuple[list[Element], list[str]]:
        """The lines of an agent, and the items that the first of the month no longer has (D24)."""
        saisies = self._par_agent.get(agent_id, [])
        return [Element.de_la_saisie(s) for s in saisies], [
            RUBRIQUE_FERMEE.format(rubrique=s.rubrique.libelle, jour=fr(self.mois))
            for s in saisies
            if not s.rubrique.ouverte_le(self.mois)
        ]

    def sans_service(self, agents: Iterable[int]) -> list[SaisiePaie]:
        """The entries of the agents who are not among those the month pays (D25)."""
        payes = set(agents)
        return [s for pk, saisies in self._par_agent.items() if pk not in payes for s in saisies]


def total(elements: Iterable[Element], nature: str) -> Decimal:
    return sum((e.montant for e in elements if e.rubrique.nature == nature), Decimal("0.00"))


def par_grade(
    rubrique: RubriquePaie, montants: list[tuple[date, Decimal | None]], dus: int, base: int
) -> list[Element]:
    """D3 to D6: the lines of an item per grade. `montants` gives each counted day in service its
    monthly amount, None on the days when the item is closed. A grade at zero has its days, and no
    line."""
    ouverts = [(jour, montant) for jour, montant in montants if montant is not None]
    return [
        Element(rubrique, p.montant, du=p.du, au=p.au, jours=p.jours, mensuel=p.mensuel)
        for p in parts_mensuelles(ouverts, len(montants), dus, base)
        if p.mensuel
    ]


def tous_les_grades(
    rubriques: Iterable[RubriquePaie],
    jours: list[tuple[date, object]],
    montants,
    dus: int,
    base: int,
) -> tuple[list[Element], list[str]]:
    """The items per grade of an agent, whose grade each counted day is in `jours`, and what is
    missing: each item told once, on its first day without an amount (D24)."""
    elements, manques = [], []
    for rubrique in rubriques:
        valeurs, manque = [], ""
        for jour, grade in jours:
            if not rubrique.ouverte_le(jour):
                valeurs.append((jour, None))
                continue
            montant, raison = montants.montant(rubrique, jour, grade)
            manque = manque or raison
            valeurs.append((jour, montant))
        if not manque:
            elements += par_grade(rubrique, valeurs, dus, base)
        elif rubrique.nature == NatureRubrique.COTISATION_PATRONALE:
            elements.append(Element(rubrique, None))  # stops nobody
        else:
            manques.append(manque)
    return elements, manques
