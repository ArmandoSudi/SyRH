"""What the career events of a month change to the pay: the interim bonus and the deductions decided
by a sanction (variable items D11 to D20, specs/2026-12-15-variable-items). The monthly statement
does not hold them, so the validated records are read directly (D13).

A sanction never leaves this module but as dates, a rate and an amount (D20).
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby

from apps.agents.durees import ajoute_mois
from apps.agents.models import VALIDEE, Interim, Sanction
from apps.agents.service import par_agent

from .cotisations import arrondi


@dataclass(frozen=True)
class PartMensuelle:
    """Days in a row with the same monthly amount: of an interim (D14), or of an item per grade
    (typed items D4)."""

    du: date
    au: date
    mensuel: Decimal
    jours: int
    montant: Decimal


@dataclass(frozen=True)
class RetenueDecision:
    """One deduction decided by a sanction, over the days it covers in the month."""

    du: date
    au: date
    taux: int
    jours: int
    montant: Decimal
    reduite: bool  # brought down so that the net pay stays above zero (D17)


@dataclass
class _Retenue:
    """A sanction's rate, from a day until another, not included."""

    agent_id: int
    du: date
    fin: date
    taux: int


class Carriere:
    """The validated interims and deductions of the month, read once for every agent."""

    def __init__(self, mois: date, fin: date, agents: Iterable[int]):
        agents = set(agents)
        self.interims = par_agent(
            Interim.objects.filter(
                VALIDEE, agent_id__in=agents, date_debut__lte=fin, date_fin__gte=mois
            ).order_by("date_debut")
        )
        # A deduction lasts twelve months at most.
        sanctions = Sanction.objects.filter(
            VALIDEE,
            agent_id__in=agents,
            taux_retenue__isnull=False,
            date_effet__lte=fin,
            date_effet__gte=ajoute_mois(mois, -12),
        ).order_by("date_effet", "pk")
        self.retenues = par_agent(
            _Retenue(s.agent_id, s.date_effet, s.fin_retenue(), s.taux_retenue)
            for s in sanctions
            if s.fin_retenue() and s.fin_retenue() > mois
        )

    def jours_interim(self, agent_id: int, jours: list[date]) -> list[date]:
        rows = self.interims.get(agent_id, [])
        return [j for j in jours if any(i.date_debut <= j <= i.date_fin for i in rows)]


def _longue(jours: Sequence[int]) -> int:
    """The index of the most days, the latest on a tie."""
    return max(range(len(jours)), key=lambda n: (jours[n], n))


def parts_mensuelles(
    montants: list[tuple[date, Decimal]], service: int, dus: int, base: int
) -> list[PartMensuelle]:
    """D12, D14: what the days covered give, each with its monthly amount, for an agent with
    `service` counted days in service and `dus` days due. Covered all along, they get the days due;
    otherwise the days counted, one less than the days due at most."""
    if not montants:
        return []
    groupes = [list(g) for _, g in groupby(montants, key=lambda m: m[1])]
    jours = [len(g) for g in groupes]
    total = sum(jours)
    voulu = dus if total == service else max(1, min(total, dus - 1))
    jours[_longue(jours)] += voulu - total
    return [
        PartMensuelle(g[0][0], g[-1][0], g[0][1], n, arrondi(g[0][1] * n / base))
        for g, n in zip(groupes, jours, strict=True)
    ]


def retenues_decision(
    retenues: list[_Retenue], periodes: list, jours: list[date], base: int, maximum: Decimal
) -> list[RetenueDecision]:
    """D15 to D17: what the deductions take from the base salary of `jours`, the counted days in
    service without an unjustified absence; `maximum` is all they may take together. `periodes` are
    the month's, with their days due and of absence."""
    resultat = []
    libres = [p.jours_dus - p.jours_absence for p in periodes]
    for retenue in retenues:
        couverts = [j for j in jours if retenue.du <= j < retenue.fin]
        if not couverts or not sum(libres):
            continue
        if len(couverts) == len(jours):
            parts = libres
        else:
            parts = [
                min(libre, sum(p.du <= j <= p.au for j in couverts))
                for p, libre in zip(periodes, libres, strict=True)
            ]
            exces = sum(parts) - max(1, sum(libres) - 1)
            if exces > 0:
                parts[_longue(parts)] -= exces
        salaire = sum(p.salaire_mensuel * n for p, n in zip(periodes, parts, strict=True))
        montant = arrondi(salaire * retenue.taux / (base * 100))
        pris = min(montant, maximum)
        maximum -= pris
        resultat.append(
            RetenueDecision(
                retenue.du,
                retenue.fin - timedelta(days=1),
                retenue.taux,
                sum(parts),
                pris,
                pris < montant,
            )
        )
    return resultat
