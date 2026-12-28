"""The days many agents are in service, in one query per table whatever their number (attendance
report D2, base salary D1 and D15): under a validated contract, not suspended, not gone. The same
rule as Agent.statut_au(), which answers for one agent and one day."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from django.db.models import Q

from .models import VALIDEE, Contrat, Sortie, Suspension, validee


def par_agent(rows: Iterable) -> dict[int, list]:
    groupes = defaultdict(list)
    for row in rows:
        groupes[row.agent_id].append(row)
    return groupes


def dernier(rows: list, jour: date, champ: str = "date_effet"):
    """The last of the rows, sorted by date, that has started on the day."""
    return next((row for row in reversed(rows) if getattr(row, champ) <= jour), None)


def _suspendu(suspensions: list[Suspension], jour: date) -> bool:
    """As Agent.suspension_au(): past its planned end, a suspension runs until the return."""
    periode = dernier(suspensions, jour, "date_debut")
    if periode is None:
        return False
    reprise = getattr(periode, "reprise", None)
    return reprise is None or not validee(reprise) or reprise.date_reprise > jour


class JoursDeService:
    """Who is in service on each day from `debut` to `fin`, for every agent or those given."""

    def __init__(self, debut: date, fin: date, agents: Iterable[int] | None = None):
        choix = Q() if agents is None else Q(agent_id__in=list(agents))
        self._contrats = par_agent(
            Contrat.objects.filter(VALIDEE, choix, date_debut__lte=fin).filter(
                Q(date_fin__isnull=True) | Q(date_fin__gte=debut)
            )
        )
        self._sorties = dict(
            Sortie.objects.filter(VALIDEE, choix, date_sortie__lt=fin).values_list(
                "agent_id", "date_sortie"
            )
        )
        self._suspensions = par_agent(
            Suspension.objects.filter(VALIDEE, choix, date_debut__lte=fin)
            .select_related("reprise__operation")
            .order_by("date_debut")
        )

    @property
    def agents(self) -> list[int]:
        """The agents with a contract in the period, in service or not."""
        return list(self._contrats)

    def en_service(self, agent_id: int, jour: date) -> bool:
        return (
            any(c.en_vigueur(jour) for c in self._contrats.get(agent_id, []))
            and not (agent_id in self._sorties and self._sorties[agent_id] < jour)
            and not _suspendu(self._suspensions.get(agent_id, []), jour)
        )
