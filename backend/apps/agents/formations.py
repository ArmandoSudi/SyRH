"""The days an agent spends in training, as absences, pay and attendance see them
(specs/2026-12-28-training-absences). The module Formation gives them: it registers itself in
`sources` at start, so that this module does not depend on it."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from apps.referentiels.models import EffetPaie, NatureAbsence, TypeAbsence


@dataclass(frozen=True)
class Periode:
    """A training, first and last day included."""

    debut: date
    fin: date
    libelle: str


# Each gives the trainings that touch a period, by agent: (first day, last day, agents or None).
Source = Callable[[date, date, Iterable[int] | None], dict[int, list[Periode]]]
sources: list[Source] = []


def periodes(debut: date, fin: date, agents: Iterable[int] | None = None):
    """Agent id -> their trainings that touch the period."""
    agents = None if agents is None else list(agents)
    resultat: dict[int, list[Periode]] = defaultdict(list)
    for source in sources:
        for agent_id, lues in source(debut, fin, agents).items():
            resultat[agent_id] += lues
    return resultat


def sans_solde(type_absence: TypeAbsence) -> bool:
    """An absence that withholds the salary, with no nature of its own (D2)."""
    return (
        type_absence.effet_paie in (EffetPaie.NON_REMUNEREE, EffetPaie.RETENUE_SALAIRE)
        and type_absence.nature == NatureAbsence.ORDINAIRE
    )


def incompatible(type_absence: TypeAbsence) -> bool:
    """Not entered on a day of training: unpaid, or annual leave (D3)."""
    return sans_solde(type_absence) or type_absence.compte_conge


def hors_formation(debut: date, fin: date, formations: Iterable[Periode]):
    """The period without the days of training: (first day, last day), in order."""
    for formation in sorted(formations, key=lambda p: p.debut):
        if formation.fin < debut or formation.debut > fin:
            continue
        if formation.debut > debut:
            yield debut, formation.debut - timedelta(days=1)
        debut = formation.fin + timedelta(days=1)
        if debut > fin:
            return
    yield debut, fin
