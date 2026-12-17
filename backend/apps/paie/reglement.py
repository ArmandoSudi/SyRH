"""What a month pays of the final settlements (final settlement D7 to D13,
specs/2026-12-17-final-settlement).

Reglements.du_mois() reads those the month pays; prestation.calculer() then asks for each agent's
lines. An agent with no day in service in the month is then paid for their settlement alone (D8)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from django.db.models import Exists, OuterRef, Prefetch, Q

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import VALIDEE, Sortie
from apps.referentiels.models import Grade, fr
from apps.validations.models import StatutOperation

from .cotisations import SANS_RUBRIQUE, arrondi
from .elements import RUBRIQUE_FERMEE, Element
from .models import (
    STATUTS_RETENUS,
    BulletinPaie,
    CloturePaie,
    DecompteFinal,
    LigneDecompte,
    PeriodePaie,
    RoleRubrique,
)

if TYPE_CHECKING:
    from .prestation import Montants


@dataclass(frozen=True)
class Reglement:
    """A décompte in the month that pays it."""

    decompte: DecompteFinal
    sortie: Sortie
    lignes: list[LigneDecompte]

    def elements(
        self, mois: date, base: int, grade: Grade | None, montants: "Montants"
    ) -> tuple[list[Element], list[str]]:
        """The lines of the payslip, and what is missing. The leave is paid at the grade and the
        scale of the last day of service (D9)."""
        elements = [
            Element(li.rubrique, li.montant, motif=li.motif, decompte=True) for li in self.lignes
        ]
        manques = [
            RUBRIQUE_FERMEE.format(rubrique=li.rubrique.libelle, jour=fr(mois))
            for li in self.lignes
            if not li.rubrique.ouverte_le(mois)
        ]
        jours = self.decompte.jours_conge
        if not jours or grade is None:  # a missing grade is told by the calculation
            return elements, manques
        rubrique = montants.rubrique(RoleRubrique.CONGE, mois)
        mensuel, manque = montants.lire(RoleRubrique.SALAIRE_BASE, self.sortie.date_sortie, grade)
        if rubrique is None:
            manque = SANS_RUBRIQUE.format(role=RoleRubrique.CONGE.label, jour=fr(mois))
        if manque:
            return elements, [*manques, manque]
        # Multiplied before it is divided, as the days of the month are.
        montant = arrondi(mensuel * jours / base)
        conge = Element(rubrique, montant, mensuel=mensuel, quantite=jours, decompte=True)
        return [conge, *elements] if montant else elements, manques


class Reglements:
    """The décomptes that the month starting on `mois` pays, for every agent or those given."""

    def __init__(self, par_agent: dict[int, Reglement]):
        self._par_agent = par_agent

    @classmethod
    def du_mois(cls, mois: date, agents: Iterable[int] | None = None) -> "Reglements":
        """D7: validated, not paid yet, the exit being of this month or before. Only the first month
        not closed pays them."""
        cloturees = CloturePaie.objects.filter(
            periode=OuterRef("pk"), remplace=False, operation__statut=StatutOperation.VALIDEE
        )
        if PeriodePaie.objects.filter(~Exists(cloturees), mois__lt=mois).exists():
            return cls({})
        choix = Q() if agents is None else Q(agent_id__in=list(agents))
        payes = BulletinPaie.objects.filter(
            decompte=OuterRef("pk"),
            cloture__remplace=False,
            cloture__operation__statut__in=STATUTS_RETENUS,
            cloture__periode__mois__lt=mois,
        )
        decomptes = DecompteFinal.objects.filter(
            ~Exists(payes), choix, retire=False, operation__statut=StatutOperation.VALIDEE
        ).prefetch_related(Prefetch("lignes", LigneDecompte.objects.select_related("rubrique")))
        par_agent = {d.agent_id: d for d in decomptes}
        sorties = Sortie.objects.filter(
            VALIDEE, agent_id__in=par_agent, date_sortie__lte=fin_du_mois(mois)
        )
        return cls(
            {
                s.agent_id: Reglement(d := par_agent[s.agent_id], s, list(d.lignes.all()))
                for s in sorties
            }
        )

    @property
    def agents(self) -> set[int]:
        return set(self._par_agent)

    def de(self, agent_id: int) -> Reglement | None:
        return self._par_agent.get(agent_id)


def du_brouillon(decompte: DecompteFinal, sortie: Sortie, lignes: list[LigneDecompte]):
    """The estimate of a décompte that is not saved (D17)."""
    return Reglements({decompte.agent_id: Reglement(decompte, sortie, lignes)})
