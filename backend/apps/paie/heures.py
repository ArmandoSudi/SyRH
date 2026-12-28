"""What the overtime of a month pays (variable items D8 to D10,
specs/2026-12-15-variable-items).

- The hourly rate is the monthly base salary / 26 / 8, two general parameters.
- A band pays the hourly rate × its hours × (100 % + its rate), rounded once to the cent.
- The statement gives no dates: the parameters and the bands' rates are those of the first of the
  month, and the salary that of the first counted day in service.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.referentiels.models import (
    Cle,
    MajorationHeures,
    Parametre,
    ParametreManquant,
    TrancheHeures,
    fr,
)

from .cotisations import SANS_RUBRIQUE, arrondi
from .models import RoleRubrique, RubriquePaie

SANS_MAJORATION = "Pas de majoration « {tranche} » au {jour}."


@dataclass(frozen=True)
class HeuresPayees:
    """One line: the overtime of a band."""

    tranche: str
    minutes: int
    majoration: int  # in percent, on top of the hourly rate
    montant: Decimal


class TarifHeures:
    """The item, the hours of a day of pay and the bands' rates on the first of the month `mois`,
    read once for every agent."""

    def __init__(self, mois: date, jours: int):
        self._mois, self._jours = mois, jours
        self._rubrique = (
            RubriquePaie.objects.ouvertes(mois).filter(role=RoleRubrique.HEURES_SUP).exists()
        )
        self._majorations = dict(
            MajorationHeures.objects.ouvertes(mois).values_list("tranche", "taux")
        )
        self._heures, self._sans_heures = None, ""
        try:
            self._heures = Parametre.valeur_au(Cle.HEURES_JOUR_PAIE, mois)
        except ParametreManquant as error:
            self._sans_heures = str(error)

    def problemes(self, minutes: Mapping[str, int]) -> list[str]:
        """What is missing to pay these minutes; nothing without any (D23)."""
        if not minutes:
            return []
        manques = []
        if not self._rubrique:
            manques.append(
                SANS_RUBRIQUE.format(role=RoleRubrique.HEURES_SUP.label, jour=fr(self._mois))
            )
        if self._sans_heures:
            manques.append(self._sans_heures)
        return manques + [
            SANS_MAJORATION.format(tranche=TrancheHeures(tranche).label, jour=fr(self._mois))
            for tranche in TrancheHeures.values
            if tranche in minutes and tranche not in self._majorations
        ]

    def taux_horaire(self, salaire: Decimal) -> Decimal:
        """For display: the amounts are computed from the salary, never from this."""
        return salaire / (self._jours * self._heures)

    def calculer(self, minutes: Mapping[str, int], salaire: Decimal) -> list[HeuresPayees]:
        """The lines in the order of the bands. Call it only without `problemes`."""
        diviseur = self._jours * self._heures * 60 * 100
        return [
            HeuresPayees(
                tranche,
                minutes[tranche],
                self._majorations[tranche],
                arrondi(salaire * minutes[tranche] * (100 + self._majorations[tranche]) / diviseur),
            )
            for tranche in TrancheHeures.values
            if minutes.get(tranche)
        ]
