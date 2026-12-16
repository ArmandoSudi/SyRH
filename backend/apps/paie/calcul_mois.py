"""A month of pay computed: what « Calcul » shows, and what the closing saves. Its own figures come
from prestation.py, what it settles of the closed months from rappels.py, the instalments of the
loans from prets.py."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .elements import Saisies
from .models import VersementScolarite
from .prestation import Prestation, calculer
from .prets import Prets
from .rappels import Rappels
from .variables import Variables


@dataclass(frozen=True)
class PaieDuMois:
    """A month computed, for every agent or those given."""

    mois: date
    scolarite: bool
    variables: Variables
    saisies: Saisies
    lignes: list[Prestation]
    rappels_sans_paie: list[dict]

    @classmethod
    def calculer(
        cls, mois: date, agents: Iterable[int] | None = None, ajuster: bool = True
    ) -> "PaieDuMois":
        """ParametreManquant when a general parameter has no value. Without `ajuster`, the month
        alone, without what it settles of the closed ones nor the loans."""
        agents = None if agents is None else list(agents)
        rappels = Rappels.du_mois(mois, agents) if ajuster else Rappels(mois, agents)
        variables = Variables(mois, agents)
        saisies = Saisies(mois, agents)
        prets = Prets(mois, agents) if ajuster else None
        lignes = calculer(mois, agents, variables, saisies, rappels, prets)
        return cls(
            mois,
            VersementScolarite.objects.filter(periode__mois=mois).exists(),
            variables,
            saisies,
            lignes,
            rappels.sans_paie(p.agent.pk for p in lignes),
        )

    @property
    def calculees(self) -> list[Prestation]:
        return [p for p in self.lignes if not p.problemes]

    @property
    def incompletes(self) -> list[Prestation]:
        return [p for p in self.lignes if p.problemes]
