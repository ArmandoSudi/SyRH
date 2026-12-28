"""The events of the agents' files behind a difference of pay: those dated between two months, and
those validated since the first one was saved (control report D8, D9,
specs/2026-12-16-control-report).

A row outside the circuit of validation never explains a file altered afterwards: nobody approved
it. An exit has no reason here, a suspension no kind, a dependant no name nor date."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.db.models import Max
from django.db.models.functions import Coalesce

from apps.agents.models import (
    VALIDEE,
    AffiliationCNSS,
    Classement,
    Conjoint,
    Contrat,
    Enfant,
    FinDependance,
    Reprise,
    Sortie,
    Suspension,
)
from apps.agents.service import par_agent
from apps.referentiels.models import fr
from apps.validations.models import TypeOperation

from .models import CauseEcart
from .tarifs import Mois

C = CauseEcart
CLASSEMENTS = {
    TypeOperation.PROMOTION: "promotion",
    TypeOperation.AVANCEMENT: "avancement d'échelon",
}


@dataclass(frozen=True)
class Evenement:
    causes: tuple[str, ...]
    jour: date
    libelle: str  # empty: the count says it all
    valide: datetime | None  # None: outside the circuit


class Evenements:
    """Read once for every agent given."""

    def __init__(self, agents: Iterable[int], avant: Mois, apres: Mois):
        self._avant, self._apres = avant, apres
        self._par_agent: dict[int, list[Evenement]] = defaultdict(list)
        for agent_id, evenement in self._lire(list(agents)):
            self._par_agent[agent_id].append(evenement)
        for siens in self._par_agent.values():
            siens.sort(key=lambda e: e.jour)

    def _lignes(self, modele, agents: list[int], champ: str):
        return (
            modele.objects.filter(
                VALIDEE, agent_id__in=agents, **{f"{champ}__lte": self._apres.fin}
            )
            .select_related("operation")
            .annotate(
                valide=Coalesce(
                    Max("operation__decisions__date_creation"), "operation__date_modification"
                )
            )
            .order_by(champ, "pk")
        )

    def _lire(self, agents: list[int]) -> Iterator[tuple[int, Evenement]]:
        service = (C.JOURS, C.ANNUITE)
        yield from self._contrats(agents)
        for modele, champ, libelle in (
            (Suspension, "date_debut", "suspension le"),
            (Reprise, "date_reprise", "reprise le"),
            (Sortie, "date_sortie", "sortie le"),
        ):
            for row in self._lignes(modele, agents, champ):
                jour = getattr(row, champ)
                yield row.agent_id, Evenement(service, jour, f"{libelle} {fr(jour)}", row.valide)
        for row in self._lignes(Classement, agents, "date_effet"):
            type_operation = row.operation.type_operation if row.operation else None
            libelle = f"{CLASSEMENTS.get(type_operation, 'classement')} au {fr(row.date_effet)}"
            yield row.agent_id, Evenement((C.GRADE,), row.date_effet, libelle, row.valide)
        for modele, champ in (
            (Conjoint, "date_mariage"), (Enfant, "date_naissance"), (FinDependance, "date_fin"),
        ):  # fmt: skip
            for row in self._lignes(modele, agents, champ):
                yield (
                    row.agent_id,
                    Evenement((C.DEPENDANTS,), getattr(row, champ), "", row.valide),
                )
        # The affiliation has no circuit: entering the number is the event.
        for row in AffiliationCNSS.objects.filter(
            agent_id__in=agents, date_affiliation__lte=self._apres.fin
        ):
            jour = row.date_affiliation
            libelle = f"affiliation au {fr(jour)}"
            yield (
                row.agent_id, Evenement((C.AFFILIATION,), jour, libelle, row.date_creation),
            )  # fmt: skip

    def _contrats(self, agents: list[int]) -> Iterator[tuple[int, Evenement]]:
        """A contract that follows another without a gap changes nothing."""
        service = (C.JOURS, C.ANNUITE)
        for agent_id, rows in par_agent(self._lignes(Contrat, agents, "date_debut")).items():
            debuts = {row.date_debut for row in rows}
            fins = {row.date_fin for row in rows if row.date_fin}
            for row in rows:
                suit = row.date_debut - timedelta(days=1) in fins
                libelle = "" if suit else f"contrat du {fr(row.date_debut)}"
                yield agent_id, Evenement(service, row.date_debut, libelle, row.valide)
                fin = row.date_fin
                if fin and fin <= self._apres.fin and fin + timedelta(days=1) not in debuts:
                    yield agent_id, Evenement(service, fin, f"fin de contrat le {fr(fin)}", None)

    def dates(self, agent_id: int, cause: str) -> str:
        """« promotion au 01/12/2026 »: what happened from the first month to the second."""
        return ", ".join(
            e.libelle
            for e in self._par_agent.get(agent_id, [])
            if cause in e.causes and e.libelle and self._avant.mois <= e.jour <= self._apres.fin
        )

    def _tardifs(self, agent_id: int, cause: str) -> list[Evenement]:
        return [
            e
            for e in self._par_agent.get(agent_id, [])
            if cause in e.causes
            and e.jour <= self._avant.fin
            and e.valide is not None
            and e.valide > self._avant.connu
        ]

    def tardif(self, agent_id: int, cause: str) -> bool:
        """Whether an event of the first month was validated after its figures were saved."""
        return bool(self._tardifs(agent_id, cause))

    def dates_tardives(self, agent_id: int, cause: str) -> str:
        """Those events: « promotion au 01/11/2026 »."""
        return ", ".join(e.libelle for e in self._tardifs(agent_id, cause) if e.libelle)
