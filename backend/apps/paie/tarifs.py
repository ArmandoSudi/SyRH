"""What the rules of pay were in two months: the items, their scales and the general parameters,
read once for every agent (control report D6, specs/2026-12-16-control-report)."""

from dataclasses import dataclass
from datetime import date, datetime

from django.db.models import Prefetch

from apps.agents.jours_paie import fin_du_mois
from apps.agents.releves import du_mois
from apps.referentiels.models import Cle, Parametre, fr

from .models import (
    Bareme,
    GenreBareme,
    ModeCalcul,
    MontantGrade,
    RoleRubrique,
    RubriquePaie,
    TrancheIPR,
)

# Read on the first of the month only (deductions D9, variable items D9).
AU_PREMIER = (RoleRubrique.CNSS, RoleRubrique.IPR, RoleRubrique.HEURES_SUP)


@dataclass(frozen=True)
class Mois:
    """A month compared. `connu`: when its figures were saved; None while they are computed."""

    mois: date
    connu: datetime | None = None

    @property
    def fin(self) -> date:
        return fin_du_mois(self.mois)


def cle(rubrique: RubriquePaie) -> str:
    """What makes two items the same from one month to the other (D3)."""
    return rubrique.role or rubrique.code


class Tarifs:
    def __init__(self, avant: Mois, apres: Mois):
        self.avant, self.apres = avant, apres
        versions = Bareme.objects.order_by("date_effet").prefetch_related(
            Prefetch("montants", MontantGrade.objects.select_related("grade")),
            Prefetch("tranches", TrancheIPR.objects.order_by("pk")),
        )
        self._rubriques: dict[str, list[RubriquePaie]] = {}
        for rubrique in RubriquePaie.objects.prefetch_related(Prefetch("baremes", versions)):
            self._rubriques.setdefault(cle(rubrique), []).append(rubrique)
        self._parametres = list(Parametre.objects.all())
        self._lus: dict[tuple, str] = {}

    def _jours(self, rubrique: RubriquePaie, mois: Mois) -> tuple[date, date] | None:
        """The first and the last day of the month when the item counts."""
        if rubrique.role in AU_PREMIER or rubrique.mode_calcul == ModeCalcul.TAUX_BASE:
            return (mois.mois, mois.mois) if rubrique.ouverte_le(mois.mois) else None
        du = max(mois.mois, rubrique.date_ouverture)
        fermee = rubrique.date_fermeture
        if du > mois.fin or (fermee and fermee <= du):
            return None
        return du, mois.fin

    def ouvertes(self, nom: str, mois: Mois) -> set[int]:
        return {r.pk for r in self._rubriques.get(nom, []) if self._jours(r, mois)}

    def rubrique(self, nom: str) -> str:
        """What opened or closed between the two months, or ""."""
        avant, apres = self.ouvertes(nom, self.avant), self.ouvertes(nom, self.apres)
        textes = []
        for r in self._rubriques.get(nom, []):
            if r.pk in apres - avant:
                textes.append(f"« {r.libelle} » ouverte le {fr(r.date_ouverture)}")
            elif r.pk in avant - apres:
                textes.append(f"« {r.libelle} » fermée le {fr(r.date_fermeture)}")
        return ", ".join(textes)

    def _versions(self, nom: str, mois: Mois) -> list[Bareme]:
        """The versions in force during the month, as known when its figures were saved."""
        trouvees = []
        for rubrique in self._rubriques.get(nom, []):
            if not (jours := self._jours(rubrique, mois)):
                continue
            connues = [
                v
                for v in rubrique.baremes.all()
                if v.date_effet <= jours[1] and (not mois.connu or v.date_creation <= mois.connu)
            ]
            trouvees += [v for v in connues if v.date_effet <= jours[0]][-1:]
            trouvees += [v for v in connues if v.date_effet > jours[0]]
        return trouvees

    @staticmethod
    def _valeur(version: Bareme, grade: str):
        genre = version.rubrique.genre_bareme
        if genre == GenreBareme.PAR_GRADE:
            return next((m.montant for m in version.montants.all() if m.grade.code == grade), None)
        if genre == GenreBareme.TRANCHES_IPR:
            return tuple((t.plafond, t.taux) for t in version.tranches.all())
        return version.taux, version.montant_enfant, version.montant_epouse

    def bareme(self, nom: str, grades: tuple[str, ...]) -> str:
        """The new scale of an item, or "" when these grades get the same as before."""
        if (nom, grades) not in self._lus:
            self._lus[nom, grades] = self._bareme(nom, grades)
        return self._lus[nom, grades]

    def _bareme(self, nom: str, grades: tuple[str, ...]) -> str:
        avant, apres = self._versions(nom, self.avant), self._versions(nom, self.apres)
        if not avant or not apres:
            return ""
        if all(
            {self._valeur(v, grade) for v in avant} == {self._valeur(v, grade) for v in apres}
            for grade in grades
        ):
            return ""
        connues = {v.pk for v in avant}
        version = next((v for v in reversed(apres) if v.pk not in connues), apres[-1])
        texte = f"« {version.rubrique.libelle} », version du {fr(version.date_effet)}"
        if version.pk not in connues and version.date_effet <= self.avant.fin:
            texte += f", enregistrée après la paie {du_mois(self.avant.mois)}"
        return texte

    def parametre(self, nom: str) -> str:
        """A general parameter whose value changed, or ""."""

        def valeur(mois: Mois):
            return next(
                (
                    p.valeur
                    for p in self._parametres
                    if p.cle == nom
                    and p.date_ouverture <= mois.mois
                    and (p.date_fermeture is None or mois.mois < p.date_fermeture)
                ),
                None,
            )

        avant, apres = valeur(self.avant), valeur(self.apres)
        return "" if avant == apres else f"{Cle(nom).label} : {avant} → {apres}"
