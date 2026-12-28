"""CNSS, IPR and every « Taux × base » item of a month (deductions D5 to D13,
specs/2026-12-15-deductions; gains and benefits: typed items D8 to D11,
specs/2026-12-15-typed-items). The items, the rates and the brackets are those in force on the
first of the month, for everyone (D9); each amount is rounded once (D10)."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Prefetch, Q

from apps.referentiels.models import fr

from .models import (
    Bareme,
    BaseCalcul,
    ModeCalcul,
    NatureRubrique,
    RoleRubrique,
    RubriquePaie,
    TrancheIPR,
)

CENT = Decimal("0.01")

SANS_RUBRIQUE = "Aucune rubrique ouverte ne tient le rôle « {role} » au {jour}."
SANS_TAUX = "Pas de taux « {rubrique} » au {jour}."
SANS_TRANCHES = "Pas de tranches « {rubrique} » au {jour}."


def arrondi(montant: Decimal) -> Decimal:
    return montant.quantize(CENT, ROUND_HALF_UP)


@dataclass(frozen=True)
class Cotisation:
    """One line: what an item takes from the agent, or costs the ARPTC."""

    rubrique: RubriquePaie
    base: Decimal
    taux: Decimal | None  # None: an employer share whose rate is not known yet (Q41)
    montant: Decimal | None
    en_attente: bool = False  # the CNSS of an agent whose affiliation is pending


class Cotisations:
    """What the first of the month `mois` gives, read once for every agent. `problemes` are gaps
    that stop them all (D13)."""

    def __init__(self, mois: date):
        roles = (RoleRubrique.CNSS, RoleRubrique.IPR)
        versions = (
            Bareme.objects.filter(date_effet__lte=mois)
            .order_by("date_effet")
            .prefetch_related(Prefetch("tranches", TrancheIPR.objects.all()))
        )
        rubriques = list(
            RubriquePaie.objects.ouvertes(mois)
            .filter(Q(role__in=roles) | Q(mode_calcul=ModeCalcul.TAUX_BASE))
            .order_by("ordre", "code")
            .prefetch_related(Prefetch("baremes", versions))
        )

        def de(nature):
            return [r for r in rubriques if r.nature == nature]

        self.gains = de(NatureRubrique.GAIN)
        self.avantages = de(NatureRubrique.AVANTAGE_LEGAL)
        self.retenues = de(NatureRubrique.RETENUE)
        self.patronales = de(NatureRubrique.COTISATION_PATRONALE)
        self.versions = {r.pk: next(reversed(r.baremes.all()), None) for r in rubriques}
        tenus = {r.role for r in self.retenues}
        self.problemes = [
            SANS_RUBRIQUE.format(role=role.label, jour=fr(mois))
            for role in roles
            if role not in tenus
        ] + [
            (SANS_TRANCHES if r.role == RoleRubrique.IPR else SANS_TAUX).format(
                rubrique=r.libelle, jour=fr(mois)
            )
            for r in (*self.gains, *self.avantages, *self.retenues)
            if self.versions[r.pk] is None
        ]

    def calculer_gains(self, salaire: Decimal, brut: Decimal) -> list[Cotisation]:
        """The gains, `brut` being the gross total without them. One that is a rate of the gross
        total counts those on the base salary, never another like itself (typed items D10)."""
        fixes = [r for r in self.gains if r.base != BaseCalcul.BRUT]
        lignes = {r.pk: self._ligne(r, salaire, brut, True) for r in fixes}
        brut += sum(ligne.montant for ligne in lignes.values())
        return [lignes.get(r.pk) or self._ligne(r, salaire, brut, True) for r in self.gains]

    def calculer_avantages(self, salaire: Decimal, brut: Decimal) -> list[Cotisation]:
        return [self._ligne(r, salaire, brut, True) for r in self.avantages]

    def calculer(
        self, salaire: Decimal, brut: Decimal, affilie: bool
    ) -> tuple[list[Cotisation], list[Cotisation]]:
        """The deductions and the employer shares, in the order of the items. Call it only
        without `problemes`."""
        return (
            [self._ligne(r, salaire, brut, affilie) for r in self.retenues],
            [self._ligne(r, salaire, brut, affilie) for r in self.patronales],
        )

    def _ligne(self, rubrique, salaire, brut, affilie) -> Cotisation:
        base = brut if rubrique.base == BaseCalcul.BRUT else salaire
        version = self.versions[rubrique.pk]
        if version is None:
            return Cotisation(rubrique, base, None, None)
        if rubrique.role == RoleRubrique.IPR:
            # The rate of the bracket applies to the whole base; the last has no ceiling (D7).
            taux = next(
                t.taux for t in version.tranches.all() if t.plafond is None or base <= t.plafond
            )
        else:
            taux = version.taux
        if rubrique.role == RoleRubrique.CNSS and not affilie:
            return Cotisation(rubrique, base, taux, Decimal("0.00"), en_attente=True)
        return Cotisation(rubrique, base, taux, arrondi(base * taux / 100))
