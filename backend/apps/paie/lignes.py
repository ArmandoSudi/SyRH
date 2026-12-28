"""The lines of a payslip, from the calculation of a month (payroll run D7, D8,
specs/2026-12-16-payroll-run): those the closing saves, and those a closed month would have today
(retroactive adjustments D3, specs/2026-12-16-retroactive-adjustments)."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import Q

from apps.referentiels.models import TrancheHeures

from .models import NatureRubrique, RoleRubrique, RubriquePaie
from .prestation import Prestation

if TYPE_CHECKING:
    from .rappels import Rappel

N = NatureRubrique
R = RoleRubrique


class RubriquesParRole:
    """The items the engine finds by role, over the month."""

    def __init__(self, mois: date, fin: date):
        self._par_role: dict[str, list[RubriquePaie]] = {}
        ouvertes = RubriquePaie.objects.exclude(role="").filter(
            Q(date_fermeture=None) | Q(date_fermeture__gt=mois), date_ouverture__lte=fin
        )
        for rubrique in ouvertes.order_by("date_ouverture"):
            self._par_role.setdefault(rubrique.role, []).append(rubrique)

    def lire(self, role: str, jour: date) -> RubriquePaie:
        """The item open on the day, else the month's: the absence of a period may fall after
        the item's first day while the period starts before it."""
        tenues = self._par_role[role]
        return next((r for r in tenues if r.ouverte_le(jour)), tenues[0])


@dataclass
class Ligne:
    """A line of the payslip before it is saved. The nature is the one the calculation gave the
    amount, so the lines always add up to the totals (D8)."""

    rubrique: RubriquePaie
    nature: str
    montant: Decimal
    valeurs: dict = field(default_factory=dict)
    rappel: "Rappel | None" = None  # the adjustment it belongs to

    def champs(self) -> dict:
        return {
            "rubrique": self.rubrique,
            "libelle": self.rubrique.libelle,
            "libelle_en": self.rubrique.libelle_en,
            "nature": self.nature,
            "ordre": self.rubrique.ordre,
            "montant": self.montant,
            **self.valeurs,
        }


def lignes_du_bulletin(p: Prestation, mois: date, roles: RubriquesParRole) -> list[Ligne]:
    """D7: the lines in the order of the payslip, those at zero left out but a pending CNSS."""
    lignes = _par_jours(p, roles)
    if p.scolarite and p.scolarite.total:
        lignes.append(
            Ligne(roles.lire(R.PRIME_SCOLARITE, p.famille.au), N.GAIN, p.scolarite.total,
                  {"quantite": p.scolarite.enfants, "taux_unitaire": p.scolarite.montant})
        )  # fmt: skip
    for h in p.heures:
        lignes.append(
            Ligne(roles.lire(R.HEURES_SUP, mois), N.GAIN, h.montant,
                  {"quantite": Decimal(h.minutes) / 60, "taux": h.majoration,
                   "precision": TrancheHeures(h.tranche).label})
        )  # fmt: skip
    for i in p.interims:
        lignes.append(
            Ligne(roles.lire(R.INTERIM, i.du), N.GAIN, i.montant,
                  {"jours": i.jours, "mensuel": i.mensuel})
        )  # fmt: skip
    for d in p.decisions:
        lignes.append(
            Ligne(roles.lire(R.DECISION, max(d.du, mois)), N.RETENUE, d.montant,
                  {"jours": d.jours, "taux": d.taux})
        )  # fmt: skip
    for e in p.elements:
        lignes.append(
            Ligne(e.rubrique, e.rubrique.nature, e.montant,
                  {champ: getattr(e, champ)
                   for champ in ("jours", "mensuel", "base", "taux", "quantite", "taux_unitaire",
                                 "decompte")})
        )  # fmt: skip
    for nature, cotisations in ((N.RETENUE, p.retenues), (N.COTISATION_PATRONALE, p.patronales)):
        for c in cotisations:
            lignes.append(
                Ligne(c.rubrique, nature, c.montant,
                      {"base": c.base, "taux": c.taux, "en_attente": c.en_attente})
            )  # fmt: skip
    for r in p.rattrapages:
        lignes.append(
            Ligne(r.rubrique, N.RETENUE, r.montant,
                  {"base": r.base, "taux": r.taux, "mois": r.mois})
        )  # fmt: skip
    for rappel in p.rappels:
        for r in rappel.lignes:
            lignes.append(
                Ligne(r.rubrique, r.nature, r.montant,
                      {"base": r.base, "taux": r.taux, "en_attente": r.en_attente,
                       "mois": rappel.mois}, rappel)
            )  # fmt: skip
    if p.trop_percu:
        lignes.append(
            Ligne(p.trop_percu.rubrique, N.RETENUE, p.trop_percu.montant,
                  {"reporte": p.trop_percu.montant < 0})
        )  # fmt: skip
    for r in p.prets:
        lignes.append(
            Ligne(r.rubrique, N.RETENUE, r.montant, {"pret": r.pret, "reste": r.reste})
        )  # fmt: skip
    lignes = [ligne for ligne in lignes if ligne.montant or ligne.valeurs.get("en_attente")]
    rang = N.values.index
    # An adjustment follows the month's own line, the oldest month first (adjustments D15).
    lignes.sort(
        key=lambda li: (
            rang(li.nature), li.rubrique.ordre, li.rubrique.code, li.rappel is not None,
            li.valeurs.get("mois") or date.min,
        )
    )  # fmt: skip
    _verifier(p, lignes)
    return lignes


def _par_jours(p: Prestation, roles: RubriquesParRole) -> list[Ligne]:
    """What follows the days of each period: a line per item and monthly amount."""
    lignes: dict[tuple, Ligne] = {}
    for periode in p.periodes:
        for role, nature, mensuel, jours, montant in (
            (R.SALAIRE_BASE, N.GAIN, periode.salaire_mensuel, periode.jours_dus,
             periode.salaire_base),
            (R.ANCIENNETE, N.GAIN, periode.anciennete_annuelle * periode.annees,
             periode.jours_dus, periode.prime_anciennete),
            (R.ALLOCATIONS_FAMILIALES, N.GAIN, periode.famille_mensuelle, periode.jours_dus,
             periode.allocations),
            (R.LOGEMENT, N.AVANTAGE_LEGAL, periode.logement_mensuel, periode.jours_dus,
             periode.logement),
            (R.TRANSPORT, N.AVANTAGE_LEGAL, periode.transport_mensuel,
             periode.jours_dus - periode.jours_sans_transport, periode.transport),
            (R.ABSENCE, N.RETENUE, periode.salaire_mensuel + periode.transport_mensuel,
             periode.jours_absence, periode.retenue),
        ):  # fmt: skip
            if not montant:
                continue
            rubrique = roles.lire(role, periode.du)
            ligne = lignes.setdefault(
                (rubrique.pk, mensuel),
                Ligne(rubrique, nature, Decimal("0.00"), {"jours": 0, "mensuel": mensuel}),
            )
            ligne.montant += montant
            ligne.valeurs["jours"] += jours
    return list(lignes.values())


def _verifier(p: Prestation, lignes: Iterable[Ligne]) -> None:
    """D8: a payslip is never changed once saved, so one that does not add up is not saved."""
    for nature, attendu in (
        (N.GAIN, p.total_brut), (N.AVANTAGE_LEGAL, p.avantages), (N.RETENUE, p.total_retenues),
    ):  # fmt: skip
        somme = sum((li.montant for li in lignes if li.nature == nature), Decimal(0))
        if somme != attendu:
            raise RuntimeError(f"{p.agent.matricule} : {nature} {somme} au lieu de {attendu}")
