"""The month's variable items, read once for every agent (variable items D1 to D7,
specs/2026-12-15-variable-items).

- Once the month's statement is validated, the absences and the overtime are its frozen lines (D1).
- Before that, they are today's validated records: the figures are provisional (D2).
- A month before the first statement will never have one: its figures stay live (D5).
- The corrections of earlier months, in the month's statement, are not in its own figures: they are
  paid as adjustments (retroactive adjustments D5, rappels.py), which read the earlier month with
  the statements validated since (`releves_au`).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from django.db import models

from apps.agents.heures_sup import decompte
from apps.agents.jours_paie import absences_paie, fin_du_mois
from apps.agents.models import LigneHeures, LigneReleve
from apps.agents.releves import valides
from apps.agents.service import par_agent


class Source(models.TextChoices):
    """Where the month's absences and overtime come from."""

    VALIDE = "valide", "Relevé validé"
    PROVISOIRE = "provisoire", "Provisoire"
    ANTERIEUR = "anterieur", "Avant le premier relevé"


def mois_transmis() -> set[date]:
    """The months whose statement is validated."""
    return set(valides().values_list("mois", flat=True))


def source(mois: date, transmis: set[date]) -> Source:
    if mois in transmis:
        return Source.VALIDE
    if transmis and mois < min(transmis):
        return Source.ANTERIEUR
    return Source.PROVISOIRE


@dataclass(frozen=True)
class AbsencePaie:
    """An absence that changes pay, within the month."""

    type_nom: str
    effet: str
    du: date
    au: date


@dataclass
class Correction:
    """What the month's statement changes to an earlier month, plus or minus (D6)."""

    mois: date
    jours: dict[str, int] = field(default_factory=dict)  # by effect on pay
    minutes: dict[str, int] = field(default_factory=dict)  # by overtime band


def _absences(ligne: LigneReleve) -> list[AbsencePaie]:
    return [
        AbsencePaie(
            a["type_nom"],
            ligne.effet_paie,
            date.fromisoformat(a["du"]),
            date.fromisoformat(a["au"]),
        )
        for a in ligne.absences
    ]


class Variables:
    """The absences, the overtime and the corrections of the month starting on `mois`. With
    `releves_au`, as the statements validated up to that month have corrected it since."""

    def __init__(
        self, mois: date, agents: Iterable[int] | None = None, releves_au: date | None = None
    ):
        self.source = source(mois, mois_transmis())
        self.absences: dict[int, list[AbsencePaie]] = defaultdict(list)
        # The days of the statement by effect, for an agent in service all month (D3).
        self.jours: dict[int, dict[str, int]] = defaultdict(dict)
        self.minutes: dict[int, dict[str, int]] = defaultdict(dict)
        self.corrections: dict[int, list[Correction]] = {}
        self._agents = None if agents is None else set(agents)
        if self.source == Source.VALIDE:
            self._lire_releve(mois)
            if releves_au is not None:
                self._corriger(mois, releves_au)
        else:
            self._lire_dossiers(mois)

    def sans_service(self, agents: Iterable[int]) -> dict[int, int]:
        """The minutes of the agents who are not among those the month pays (D7)."""
        payes = set(agents)
        return {
            agent_id: sum(minutes.values())
            for agent_id, minutes in self.minutes.items()
            if agent_id not in payes
        }

    def _garder(self, agent_id: int) -> bool:
        return self._agents is None or agent_id in self._agents

    def _lire_releve(self, mois: date) -> None:
        releve = valides().get(mois=mois)
        corrections: dict[int, dict[date, Correction]] = defaultdict(dict)

        def correction(ligne) -> Correction:
            return corrections[ligne.agent_id].setdefault(ligne.mois, Correction(ligne.mois))

        for ligne in releve.lignes.all():
            if not self._garder(ligne.agent_id):
                continue
            if ligne.mois != mois:
                correction(ligne).jours[ligne.effet_paie] = ligne.jours
                continue
            self.jours[ligne.agent_id][ligne.effet_paie] = ligne.jours
            self.absences[ligne.agent_id] += _absences(ligne)
        for absences in self.absences.values():
            absences.sort(key=lambda a: a.du)
        for ligne in releve.heures.all():
            if not self._garder(ligne.agent_id):
                continue
            if ligne.mois != mois:
                correction(ligne).minutes[ligne.tranche] = ligne.minutes
            else:
                self.minutes[ligne.agent_id][ligne.tranche] = ligne.minutes
        self.corrections = {
            agent_id: [par_mois[m] for m in sorted(par_mois)]
            for agent_id, par_mois in corrections.items()
        }

    def _corriger(self, mois: date, releves_au: date) -> None:
        """What the later statements changed to the month: days and minutes to add, plus or minus,
        and the absences as they were at the last of them."""
        apres = {
            "releve__in": valides().filter(mois__gt=mois, mois__lte=releves_au),
            "mois": mois,
        }
        for ligne in LigneReleve.objects.filter(**apres).order_by("releve__mois"):
            agent_id, effet = ligne.agent_id, ligne.effet_paie
            if not self._garder(agent_id):
                continue
            jours = self.jours[agent_id].get(effet, 0) + ligne.jours
            self.jours[agent_id][effet] = jours
            self.absences[agent_id] = [a for a in self.absences[agent_id] if a.effet != effet]
            if jours > 0:
                self.absences[agent_id] += _absences(ligne)
            else:
                del self.jours[agent_id][effet]
        for absences in self.absences.values():
            absences.sort(key=lambda a: a.du)
        for ligne in LigneHeures.objects.filter(**apres):
            if self._garder(ligne.agent_id):
                minutes = self.minutes[ligne.agent_id]
                minutes[ligne.tranche] = minutes.get(ligne.tranche, 0) + ligne.minutes
                if minutes[ligne.tranche] <= 0:
                    del minutes[ligne.tranche]

    def _lire_dossiers(self, mois: date) -> None:
        fin = fin_du_mois(mois)
        for agent_id, rows in par_agent(absences_paie(mois, fin)).items():
            if self._garder(agent_id):
                self.absences[agent_id] = [
                    AbsencePaie(
                        row.type.nom,
                        row.type.effet_paie,
                        max(row.date_debut, mois),
                        min(row.fin_absence, fin),
                    )
                    for row in rows
                ]
        for (agent_id, tranche), minutes in decompte(mois, mois)[mois].items():
            if self._garder(agent_id) and minutes:
                self.minutes[agent_id][tranche] = minutes
