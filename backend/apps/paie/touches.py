"""Whose closed months may have changed since a moment (retroactive adjustments D20,
specs/2026-12-16-retroactive-adjustments).

Computing every closed month again for everyone would take longer each month. What a month is
computed from is dated, audited and never written in bulk, so a change leaves a trace: the row's own
date, that of its validation, or the deletion in the audit log. A row that did not count before and
starts after the month changes nothing in it. Everything else does, in doubt included: an agent
computed for nothing costs time, an agent missed is not paid.

The absences and the overtime of a month with a statement come from the statements: rappels.py
reads their corrections."""

from datetime import date, datetime

from django.contrib.contenttypes.models import ContentType
from django.db.models import Max, Q

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import (
    Absence,
    Classement,
    Conjoint,
    Contrat,
    Enfant,
    FinDependance,
    HeuresSup,
    Interim,
    Reprise,
    Sanction,
    Sortie,
    Suspension,
)
from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    Echelon,
    JourFerie,
    MajorationHeures,
    Parametre,
    TypeAbsence,
    TypeSuspension,
)

from .models import Bareme, MontantGrade, RubriquePaie, TrancheIPR

# The files of the agents, with the day from which a row counts.
DOSSIERS = {
    Contrat: "date_debut",
    Suspension: "date_debut",
    Reprise: "date_reprise",
    Sortie: "date_sortie",
    Classement: "date_effet",
    Conjoint: "date_mariage",
    Enfant: "date_naissance",
    FinDependance: "date_fin",
    Interim: "date_debut",
    Sanction: "date_effet",
    # Read by the months before the first statement only (variable items D5).
    Absence: "date_debut",
    HeuresSup: "date",
}
# The rules of pay, which are everyone's.
REGLES = {
    Bareme: "date_effet",
    MontantGrade: "bareme__date_effet",
    TrancheIPR: "bareme__date_effet",
    RubriquePaie: "date_ouverture",
    JourFerie: "date_ouverture",
    Parametre: "date_ouverture",
    MajorationHeures: "date_ouverture",
    Echelon: "date_ouverture",
    TypeSuspension: "date_ouverture",
    TypeAbsence: "date_ouverture",
}


class Touches:
    """What changed since `depuis`, read once for every month asked."""

    def __init__(self, depuis: datetime):
        # A change starts counting on a day; None when it may count from any.
        self._regles: list[date | None] = []
        self._dossiers: list[tuple[int, date | None]] = []
        for modele, champ in REGLES.items():
            self._regles += [
                jour if cree > depuis else None
                for jour, cree in modele.objects.filter(date_modification__gt=depuis).values_list(
                    champ, "date_creation"
                )
            ]
        for modele, champ in DOSSIERS.items():
            rows = (
                modele.objects.annotate(valide=Max("operation__decisions__date_creation"))
                .filter(
                    Q(date_modification__gt=depuis)
                    | Q(valide__gt=depuis)
                    | Q(operation__date_modification__gt=depuis)
                )
                .values_list("agent_id", champ, "date_creation", "valide")
            )
            self._dossiers += [
                (agent, jour if cree > depuis or (valide and valide > depuis) else None)
                for agent, jour, cree, valide in rows
            ]
        tables = ContentType.objects.get_for_models(*REGLES, *DOSSIERS).values()
        if EntreeAudit.objects.filter(
            date__gt=depuis, action=EntreeAudit.Action.SUPPRESSION, table__in=tables
        ).exists():
            self._regles.append(None)

    def agents(self, mois: date) -> set[int] | None:
        """Those whose month may have changed, or None for everyone."""
        fin = fin_du_mois(mois)
        if any(jour is None or jour <= fin for jour in self._regles):
            return None
        return {agent for agent, jour in self._dossiers if jour is None or jour <= fin}
