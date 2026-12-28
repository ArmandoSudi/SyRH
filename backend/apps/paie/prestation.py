"""The gains, the statutory benefits, the deductions and the net pay of a month. calculer() reads
and returns; it stores nothing. Decisions:
base salary D1 to D9 (specs/2026-12-15-base-salary), bonus D1 to D8
(specs/2026-12-15-seniority-bonus), housing and transport D1 to D9
(specs/2026-12-15-housing-transport), family D1 to D11 (specs/2026-12-15-family-allowances),
deductions D3 to D13 (specs/2026-12-15-deductions, in cotisations.py).

- Counted days run from Monday to Saturday without public holidays; a full month in service is
  26 days due, and each counted day out of service removes one (D2, D3).
- The month is cut into periods where the amounts of the agent's grade change (D4).
- A day of unpaid absence deducts 1/26 of base salary + transport of its period (D5, D6).
- The seniority bonus is the grade's amount × the completed years on the first of the month, by
  days due; an absence does not reduce it (bonus D2, D3, D6).
- The housing follows the days due; no absence reduces it (housing D1, D2).
- A day of sickness or maternity is a day without transport (transport D6, D8).
- The wife and the children are counted once, on the first of the month or the first counted day in
  service; their allowances follow the days due, and no absence reduces them (family D1 to D5).
- In the month that carries it, the school bonus is the amount per child of the grade held on that
  day × the children, up to the maximum of the parameters, in full (family D6 to D8).
- CNSS, IPR and the « Taux × base » items apply once to the month's base salary less the unpaid
  absence; the net pay is the gains + housing + transport − every deduction (deductions D4, D12).
- The absences are those of the month's validated statement, else today's (variable items D1 to D3,
  specs/2026-12-15-variable-items, in variables.py).
- The overtime of the month is a gain, by band (variable items D8 to D10, in heures.py).
- The interim bonus is the amount of the agent's own grade / 26 × the days of interim; no absence
  reduces it. A deduction decided by a sanction is its rate × the base salary of the days it
  covers, after the contributions (variable items D11 to D18, in carriere.py).
- The items added by Rémunération follow their mode and their nature (typed items D1 to D25,
  specs/2026-12-15-typed-items, in elements.py and cotisations.py). When the deductions exceed the
  pay, the agent is a gap: SyRH does not choose which one to reduce (D23).
- The CNSS of the past months paid while the affiliation was pending is withheld last, once the
  agent has a number, as far as the net pay allows (payroll run D15 to D19, in rattrapage.py).
- What a late decision changes in the closed months is added to the net pay, then what was left to
  withhold; below zero, the net pay is zero and the rest waits (retroactive adjustments D10 to D12,
  specs/2026-12-16-retroactive-adjustments, in rappels.py).
- The instalments of the loans and advances come last, as far as the net pay allows; what it cannot
  bear lengthens the loan (advances and loans D8 to D12, specs/2026-12-16-advances-and-loans, in
  prets.py). A closed month computed again has none.
- A final settlement adds its lines before the debts are withheld, and then every loan is withheld
  in full. Its agent may have no day in service in the month: they have no amount but those lines
  (final settlement D7 to D13, specs/2026-12-17-final-settlement, in reglement.py).
- An agent with a gap (no grade, no amount, no item) has no amounts but the reasons (D9).
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import Prefetch, Q

from apps.agents.durees import anciennete_au, avec_anciennete, avec_famille, limite_enfant
from apps.agents.jours_paie import Compte, ajuster, fin_du_mois
from apps.agents.models import VALIDEE, Agent, Classement
from apps.agents.service import JoursDeService, dernier, par_agent
from apps.referentiels.models import (
    Cle,
    Echelon,
    EffetPaie,
    Grade,
    JourFerie,
    Parametre,
    ParametreManquant,
    fr,
)

from .baremes import Allocations
from .carriere import (
    Carriere,
    PartMensuelle,
    RetenueDecision,
    parts_mensuelles,
    retenues_decision,
)
from .cotisations import SANS_RUBRIQUE, Cotisation, Cotisations, arrondi
from .elements import Element, Saisies, total, tous_les_grades
from .heures import HeuresPayees, TarifHeures
from .models import (
    Bareme,
    ModeCalcul,
    MontantGrade,
    NatureRubrique,
    RoleRubrique,
    RubriquePaie,
    VersementScolarite,
)
from .rattrapage import Rattrapage, a_rattraper, repartir
from .variables import Correction, Variables

if TYPE_CHECKING:
    from .prets import Prets, RetenuePret
    from .rappels import Rappel, Rappels
    from .reglement import Reglement, Reglements

# The effects that withhold the transport and nothing else (transport D6). « Retenue sur salaire »,
# the effect of sickness, is here until the ARPTC answers Q8.
SANS_TRANSPORT = (EffetPaie.TRANSPORT_RETENU, EffetPaie.RETENUE_SALAIRE)

SANS_CLASSEMENT = "Aucun classement au {jour}."
SANS_MONTANT = "Pas de montant « {rubrique} » pour le grade {grade} au {jour}."
SANS_ALLOCATIONS = "Pas de montant « {rubrique} » au {jour}."
SANS_NUMERO = "—"  # paid with a CNSS number the file no longer has
SOUS_ZERO = "Les retenues dépassent la paie du mois de {exces} USD : réduisez-en une."


@dataclass(frozen=True)
class Famille:
    """The dependants of an agent, as counted for the month (family D1, D2)."""

    au: date
    enfants: int
    epouse: bool

    def __bool__(self) -> bool:
        return bool(self.enfants or self.epouse)

    def mensuel(self, montants: Allocations) -> Decimal:
        return self.enfants * montants.enfant + (montants.epouse if self.epouse else 0)


@dataclass(frozen=True)
class Scolarite:
    """The school bonus of an agent, in the month that carries it (family D7)."""

    enfants: int = 0  # those paid for, up to the maximum
    montant: Decimal = Decimal("0.00")  # per child
    grade: Grade | None = None

    @property
    def total(self) -> Decimal:
        return self.enfants * self.montant


@dataclass(frozen=True)
class TropPercu:
    """What the adjustments left the agent owing (retroactive adjustments D10, D11)."""

    rubrique: RubriquePaie
    avant: Decimal  # before this pay
    repris: Decimal
    reporte: Decimal

    @property
    def montant(self) -> Decimal:
        """Its line, a deduction: minus when this pay postpones more than it withholds."""
        return self.repris - self.reporte

    @property
    def reste(self) -> Decimal:
        return self.avant - self.montant


@dataclass
class Periode:
    """Days in service in a row with the same amounts (D4)."""

    du: date
    au: date
    grades: list[Grade]
    salaire_mensuel: Decimal
    transport_mensuel: Decimal
    logement_mensuel: Decimal
    anciennete_annuelle: Decimal  # per completed year; zero without one (bonus D8)
    tarif_famille: Allocations  # per child and for the wife; zeros without a dependant
    annees: int
    base: int
    famille: Famille
    jours_service: int = 0
    jours_dus: int = 0
    jours_absence: int = 0  # unpaid
    jours_sans_transport: int = 0  # sickness and maternity

    @property
    def jours_libres(self) -> int:
        """The days due without any absence yet."""
        return self.jours_dus - self.jours_absence - self.jours_sans_transport

    def part(self, mensuel: Decimal, jours: int) -> Decimal:
        """D6, D7: multiplied before it is divided, so that a full month is exact."""
        return arrondi(mensuel * jours / self.base)

    @property
    def salaire_base(self) -> Decimal:
        return self.part(self.salaire_mensuel, self.jours_dus)

    @property
    def salaire_absence(self) -> Decimal:
        """The part of the base salary lost to unpaid absence (deductions D4)."""
        return self.part(self.salaire_mensuel, self.jours_absence)

    @property
    def transport_du(self) -> Decimal:
        return self.part(self.transport_mensuel, self.jours_dus)

    @property
    def transport(self) -> Decimal:
        """What is paid (transport D8, D9)."""
        return self.part(self.transport_mensuel, self.jours_dus - self.jours_sans_transport)

    @property
    def transport_retenu(self) -> Decimal:
        return self.transport_du - self.transport

    @property
    def logement(self) -> Decimal:
        return self.part(self.logement_mensuel, self.jours_dus)

    @property
    def prime_anciennete(self) -> Decimal:
        return self.part(self.anciennete_annuelle * self.annees, self.jours_dus)

    @property
    def famille_mensuelle(self) -> Decimal:
        return self.famille.mensuel(self.tarif_famille)

    @property
    def allocations(self) -> Decimal:
        return self.part(self.famille_mensuelle, self.jours_dus)

    @property
    def retenue(self) -> Decimal:
        if self.jours_absence == self.jours_dus:
            return self.salaire_base + self.transport  # nothing left over (D7)
        return self.part(self.salaire_mensuel + self.transport_mensuel, self.jours_absence)


@dataclass
class Prestation:
    """An agent's month. The amounts are None when `problemes` says why."""

    agent: Agent
    base: int
    echelon: Echelon | None  # on the last day in service
    dernier_jour: date  # the last counted day in service
    jours_service: int
    jours_dus: int
    effets: dict[str, int]  # days of absence by effect on pay
    absences: list[dict]
    annees: int  # completed years of seniority on the first of the month (bonus D2)
    famille: Famille
    scolarite: Scolarite | None = None  # None outside its month
    periodes: list[Periode] = field(default_factory=list)
    problemes: list[str] = field(default_factory=list)
    numero_cnss: str = ""  # empty while the affiliation is pending (deductions D3)
    retenues: list[Cotisation] = field(default_factory=list)  # without the absence
    patronales: list[Cotisation] = field(default_factory=list)
    heures: list[HeuresPayees] = field(default_factory=list)  # by band (variables D9)
    taux_horaire: Decimal | None = None  # None without overtime
    interims: list[PartMensuelle] = field(default_factory=list)  # (variables D14)
    decisions: list[RetenueDecision] = field(default_factory=list)  # (variables D17)
    corrections: list[Correction] = field(default_factory=list)  # paid as adjustments
    elements: list[Element] = field(default_factory=list)  # the added items (typed items D1)
    rattrapages: list[Rattrapage] = field(default_factory=list)  # the CNSS of past months (D18)
    reportes: list[Rattrapage] = field(default_factory=list)  # those that wait for the next pay
    rappels: list["Rappel"] = field(default_factory=list)  # (retroactive adjustments D1)
    trop_percu: TropPercu | None = None
    prets: list["RetenuePret"] = field(default_factory=list)  # (advances and loans D8)
    reglement: "Reglement | None" = None  # the final settlement this month pays
    exces: Decimal = Decimal("0.00")  # what the deductions take beyond the pay: a gap (D12 of 6.4)

    def refuser(self, raison: str) -> None:
        """A gap found once computed: no amounts are left but the reason."""
        self.problemes.append(raison)
        self.periodes, self.retenues, self.patronales, self.elements = [], [], [], []
        self.heures, self.interims, self.decisions, self.taux_horaire = [], [], [], None
        self.rappels, self.trop_percu, self.prets = [], None, []

    @property
    def grade(self) -> Grade | None:
        return self.echelon.grade if self.echelon else None

    @property
    def jours_absence(self) -> int:
        """The unpaid days, the only ones deducted (D5)."""
        return self.effets.get(EffetPaie.NON_REMUNEREE, 0)

    @property
    def jours_sans_transport(self) -> int:
        """The days of sickness and maternity (transport D6)."""
        return sum(self.effets.get(effet, 0) for effet in SANS_TRANSPORT)

    def _total(self, champ: str) -> Decimal | None:
        if self.problemes:
            return None
        return sum((getattr(p, champ) for p in self.periodes), Decimal("0.00"))

    @property
    def salaire_base(self) -> Decimal | None:
        return self._total("salaire_base")

    @property
    def transport(self) -> Decimal | None:
        return self._total("transport")

    @property
    def transport_retenu(self) -> Decimal | None:
        return self._total("transport_retenu")

    @property
    def logement(self) -> Decimal | None:
        return self._total("logement")

    @property
    def retenue(self) -> Decimal | None:
        return self._total("retenue")

    @property
    def prime_anciennete(self) -> Decimal | None:
        return self._total("prime_anciennete")

    @property
    def allocations(self) -> Decimal | None:
        return self._total("allocations")

    @property
    def prime_scolarite(self) -> Decimal | None:
        if self.problemes:
            return None
        return self.scolarite.total if self.scolarite else Decimal("0.00")

    @property
    def heures_sup(self) -> Decimal | None:
        if self.problemes:
            return None
        return sum((h.montant for h in self.heures), Decimal("0.00"))

    @property
    def prime_interim(self) -> Decimal | None:
        if self.problemes:
            return None
        return sum((i.montant for i in self.interims), Decimal("0.00"))

    @property
    def retenue_decision(self) -> Decimal | None:
        if self.problemes:
            return None
        return sum((d.montant for d in self.decisions), Decimal("0.00"))

    @property
    def rattrapage_cnss(self) -> Decimal | None:
        """The CNSS of past months withheld now (payroll run D18)."""
        if self.problemes:
            return None
        return sum((r.montant for r in self.rattrapages), Decimal("0.00"))

    def _elements(self, nature: str) -> Decimal | None:
        return None if self.problemes else total(self.elements, nature)

    def _rappels(self, nature: str) -> Decimal:
        return sum(
            (li.montant for r in self.rappels for li in r.lignes if li.nature == nature),
            Decimal("0.00"),
        )

    @property
    def total_rappels(self) -> Decimal | None:
        """What the adjustments add to the net pay, or take from it."""
        if self.problemes:
            return None
        return sum((r.net for r in self.rappels), Decimal("0.00"))

    @property
    def retenue_trop_percu(self) -> Decimal | None:
        if self.problemes:
            return None
        return self.trop_percu.montant if self.trop_percu else Decimal("0.00")

    @property
    def retenue_prets(self) -> Decimal | None:
        """The instalments of the loans and advances (advances and loans D8)."""
        if self.problemes:
            return None
        return sum((r.montant for r in self.prets), Decimal("0.00"))

    @property
    def total_decompte(self) -> Decimal | None:
        """What the lines of the final settlement add to the net pay, or take from it."""
        if self.problemes:
            return None
        lignes = [e for e in self.elements if e.decompte]
        return total(lignes, NatureRubrique.GAIN) - total(lignes, NatureRubrique.RETENUE)

    @property
    def reste_du(self) -> Decimal | None:
        """What the agent still owes after this pay (final settlement D12)."""
        if self.problemes:
            return None
        return (
            (self.trop_percu.reste if self.trop_percu else Decimal("0.00"))
            + sum(r.montant for r in self.reportes)
            + sum(r.reste for r in self.prets)
        )

    @property
    def autres_gains(self) -> Decimal | None:
        return self._elements(NatureRubrique.GAIN)

    @property
    def autres_avantages(self) -> Decimal | None:
        return self._elements(NatureRubrique.AVANTAGE_LEGAL)

    @property
    def autres_retenues(self) -> Decimal | None:
        """Without the « Taux × base » ones, which are in `retenues`."""
        return self._elements(NatureRubrique.RETENUE)

    @property
    def total_brut(self) -> Decimal | None:
        """The gains before deductions, without transport, a statutory benefit (bonus D7,
        family D10, variables D22, typed items D1)."""
        if self.problemes:
            return None
        return (
            self.salaire_base
            + self.prime_anciennete
            + self.prime_interim
            + self.heures_sup
            + self.allocations
            + self.prime_scolarite
            + self.autres_gains
            + self._rappels(NatureRubrique.GAIN)
        )

    @property
    def avantages(self) -> Decimal | None:
        """What the net pay adds to the gross total: the statutory benefits paid."""
        if self.problemes:
            return None
        rappels = self._rappels(NatureRubrique.AVANTAGE_LEGAL)
        return self.logement + self.transport + self.autres_avantages + rappels

    @property
    def prestation(self) -> Decimal | None:
        if self.problemes:
            return None
        return self.salaire_base + self.transport - self.retenue

    @property
    def base_cotisations(self) -> Decimal | None:
        """The base salary really paid (deductions D4)."""
        if self.problemes:
            return None
        return self.salaire_base - self._total("salaire_absence")

    @property
    def total_retenues(self) -> Decimal | None:
        if self.problemes:
            return None
        return (
            self.retenue
            + sum(c.montant for c in self.retenues)
            + self.retenue_decision
            + self.autres_retenues
            + self.rattrapage_cnss
            + self._rappels(NatureRubrique.RETENUE)
            + self.retenue_trop_percu
            + self.retenue_prets
        )

    @property
    def net(self) -> Decimal | None:
        if self.problemes:
            return None
        return self.total_brut + self.avantages - self.total_retenues


class Montants:
    """The amounts of the items per grade and of those the engine finds by role, read in one go:
    per grade, or for the family; the same answer as baremes.valeur_au()."""

    def __init__(self, roles: Iterable[str], fin: date):
        versions = Bareme.objects.filter(date_effet__lte=fin).order_by("date_effet")
        lignes = Prefetch("montants", MontantGrade.objects.order_by("pk"))
        self._rubriques = list(
            RubriquePaie.objects.filter(
                Q(role__in=roles) | Q(mode_calcul=ModeCalcul.BAREME_GRADE),
                date_ouverture__lte=fin,
            )
            .order_by("ordre", "code")
            .prefetch_related(Prefetch("baremes", versions.prefetch_related(lignes)))
        )
        self.par_grade = [r for r in self._rubriques if r.mode_calcul == ModeCalcul.BAREME_GRADE]
        self._valeurs = {
            version.pk: {ligne.grade_id: ligne.montant for ligne in version.montants.all()}
            for rubrique in self._rubriques
            for version in rubrique.baremes.all()
        }

    def rubrique(self, role: str, jour: date) -> RubriquePaie | None:
        return next((r for r in self._rubriques if r.role == role and r.ouverte_le(jour)), None)

    def lire(self, role: str, jour: date, grade: Grade) -> tuple[Decimal | None, str]:
        """The amount, or None and the reason (D9)."""
        rubrique = self.rubrique(role, jour)
        if rubrique is None:
            return None, SANS_RUBRIQUE.format(role=RoleRubrique(role).label, jour=fr(jour))
        return self.montant(rubrique, jour, grade)

    def montant(
        self, rubrique: RubriquePaie, jour: date, grade: Grade
    ) -> tuple[Decimal | None, str]:
        version = dernier(list(rubrique.baremes.all()), jour)
        montant = self._valeurs[version.pk].get(grade.pk) if version else None
        if montant is None:
            return None, SANS_MONTANT.format(
                rubrique=rubrique.libelle, grade=grade.code, jour=fr(jour)
            )
        return montant, ""

    def allocations(self, jour: date) -> tuple[Allocations | None, str]:
        """The two family amounts, or None and the reason (family D11)."""
        role = RoleRubrique.ALLOCATIONS_FAMILIALES
        rubrique = self.rubrique(role, jour)
        if rubrique is None:
            return None, SANS_RUBRIQUE.format(role=role.label, jour=fr(jour))
        version = dernier(list(rubrique.baremes.all()), jour)
        if version is None:
            return None, SANS_ALLOCATIONS.format(rubrique=rubrique.libelle, jour=fr(jour))
        return Allocations(version.montant_enfant, version.montant_epouse), ""


def _decouper(
    jours: list[date],
    classements: list[Classement],
    montants: Montants,
    base: int,
    annees: int,
    famille: Famille,
) -> tuple[list[Periode], list[str]]:
    """D4, D9: the periods of the days in service, and what is missing, each gap told once, on
    its first day. The seniority scale is read only with a completed year (bonus D4, D8),
    that of the allowances only with a dependant (family D11)."""
    roles = [RoleRubrique.SALAIRE_BASE, RoleRubrique.TRANSPORT, RoleRubrique.LOGEMENT]
    if annees:
        roles.append(RoleRubrique.ANCIENNETE)
    periodes: list[Periode] = []
    manques: dict[tuple, str] = {}
    for jour in jours:
        classement = dernier(classements, jour)
        if classement is None:
            manques.setdefault(("classement",), SANS_CLASSEMENT.format(jour=fr(jour)))
            continue
        grade = classement.echelon.grade
        valeurs = []
        for role in roles:
            montant, manque = montants.lire(role, jour, grade)
            if manque:
                sans_rubrique = montants.rubrique(role, jour) is None
                manques.setdefault((role, None if sans_rubrique else grade.pk), manque)
            valeurs.append(montant)
        if not annees:
            valeurs.append(Decimal("0.00"))
        allocations = Allocations(Decimal("0.00"), Decimal("0.00"))
        if famille:
            allocations, manque = montants.allocations(jour)
            if manque:
                manques.setdefault((RoleRubrique.ALLOCATIONS_FAMILIALES,), manque)
        valeurs.append(allocations)
        if None in valeurs:
            continue
        courante = periodes[-1] if periodes else None
        if courante is None or valeurs != [
            courante.salaire_mensuel,
            courante.transport_mensuel,
            courante.logement_mensuel,
            courante.anciennete_annuelle,
            courante.tarif_famille,
        ]:
            courante = Periode(jour, jour, [], *valeurs, annees, base, famille)
            periodes.append(courante)
        if grade not in courante.grades:
            courante.grades.append(grade)
        courante.au = jour
        courante.jours_service += 1
    return periodes, list(manques.values())


def _scolarite(
    famille: Famille, classements: list[Classement], montants: Montants, maximum: int | None
) -> tuple[Scolarite | None, str]:
    """D7, D11: what the agent gets, or None and the reason; nothing is read without a child."""
    if not famille.enfants:
        return Scolarite(), ""
    classement = dernier(classements, famille.au)
    if classement is None:
        return None, SANS_CLASSEMENT.format(jour=fr(famille.au))
    grade = classement.echelon.grade
    montant, manque = montants.lire(RoleRubrique.PRIME_SCOLARITE, famille.au, grade)
    if manque:
        return None, manque
    return Scolarite(min(famille.enfants, maximum), montant, grade), ""


def _primes_interim(
    jours: list[date], classements: list[Classement], montants: Montants
) -> tuple[list[tuple[date, Decimal]], str]:
    """The monthly amount of each day of interim, by the grade held that day, or the first reason
    there is none (variables D11, D23). A missing grade is already told by _decouper()."""
    primes = []
    for jour in jours:
        classement = dernier(classements, jour)
        if classement is None:
            continue
        montant, manque = montants.lire(RoleRubrique.INTERIM, jour, classement.echelon.grade)
        if manque:
            return [], manque
        primes.append((jour, montant))
    return primes, ""


def _repartir_dus(periodes: list[Periode], dus: int) -> None:
    """D4: the days counted, the difference to the longest period, the latest on a tie."""
    for periode in periodes:
        periode.jours_dus = periode.jours_service
    longue = max(reversed(periodes), key=lambda p: p.jours_service)
    longue.jours_dus += dus - sum(p.jours_service for p in periodes)


def _repartir_absences(periodes: list[Periode], champ: str, absents: list[date], total: int):
    """D5 (transport D7): each day in its period; the difference to the period with the most days
    of absence, never beyond the days due left in any. Called for the unpaid days first."""
    ordre = sorted(
        periodes, key=lambda p: (sum(p.du <= j <= p.au for j in absents), p.du), reverse=True
    )
    for periode in ordre:
        comptes = sum(periode.du <= j <= periode.au for j in absents)
        setattr(periode, champ, min(comptes, periode.jours_libres))
    reste = total - sum(getattr(p, champ) for p in periodes)
    for periode in ordre:
        jours = getattr(periode, champ)
        ajout = max(-jours, min(reste, periode.jours_libres))
        setattr(periode, champ, jours + ajout)
        reste -= ajout


def presences(mois: date, service: JoursDeService) -> tuple[list[date], dict[int, list[date]]]:
    """The counted days of the month, and those of each agent who has one in service (D2)."""
    fin = fin_du_mois(mois)
    feries = JourFerie.objects.dates(mois, fin)
    tous = [mois + timedelta(days=n) for n in range((fin - mois).days + 1)]
    comptables = [jour for jour in tous if jour.weekday() < 6 and jour not in feries]
    return comptables, {
        agent_id: jours
        for agent_id in service.agents
        if (jours := [j for j in comptables if service.en_service(agent_id, j)])
    }


def calculer(
    mois: date,
    agents: Iterable[int] | None = None,
    variables: Variables | None = None,
    saisies: Saisies | None = None,
    rappels: "Rappels | None" = None,
    prets: "Prets | None" = None,
    affilies: Mapping[int, bool] | None = None,
    reglements: "Reglements | None" = None,
) -> list[Prestation]:
    """The month starting on `mois`, for every agent in service or those given, by name.

    `rappels` is what it settles of the closed months, `prets` the loans it withholds, `reglements`
    the final settlements it pays, their agents being added to those in service. A closed
    month computed again has `affilies` instead: whether each agent it paid had a CNSS number then
    (retroactive adjustments D9). It has no catch-up nor loan, and deductions above the pay are
    kept, for they have been paid."""
    variables = variables or Variables(mois, agents)
    saisies = saisies or Saisies(mois, agents)
    fin = fin_du_mois(mois)
    base = Parametre.valeur_au(Cle.JOURS_BASE_PAIE, mois)

    service = JoursDeService(mois, fin, agents)
    comptables, presents = presences(mois, service)
    montants = Montants(
        (
            RoleRubrique.SALAIRE_BASE,
            RoleRubrique.TRANSPORT,
            RoleRubrique.LOGEMENT,
            RoleRubrique.ANCIENNETE,
            RoleRubrique.INTERIM,
            RoleRubrique.ABSENCE,
            RoleRubrique.DECISION,
            RoleRubrique.ALLOCATIONS_FAMILIALES,
            RoleRubrique.PRIME_SCOLARITE,
            RoleRubrique.CONGE,
        ),
        fin,
    )
    # Those paid for their final settlement alone too (final settlement D8).
    payes = {*presents, *(reglements.agents if reglements else ())}
    classements = par_agent(
        Classement.objects.filter(VALIDEE, agent_id__in=payes, date_effet__lte=fin)
        .select_related("echelon__grade")
        .order_by("date_effet", "pk")
    )

    carriere = Carriere(mois, fin, presents)
    cotisations = Cotisations(mois)
    tarif_heures = TarifHeures(mois, base)
    relecture = affilies is not None
    arrieres = {} if relecture else a_rattraper(mois, payes)
    limite = limite_enfant(mois)
    mois_scolarite = VersementScolarite.objects.filter(periode__mois=mois).exists()
    maximum, sans_maximum = None, ""
    if mois_scolarite:
        try:
            maximum = Parametre.valeur_au(Cle.ENFANTS_MAX, mois)
        except ParametreManquant as error:
            sans_maximum = str(error)

    def numero(agent: Agent, jour: date) -> str:
        affiliation = getattr(agent, "affiliation_cnss", None)
        tenu = affiliation and affiliation.date_affiliation <= jour
        return affiliation.numero if tenu else ""

    def solder(ligne: Prestation, retenu: list[Element]) -> None:
        """What comes after the month's own pay: the final settlement, the closed months, the CNSS
        to catch up, then the loans."""
        agent = ligne.agent.pk
        ligne.elements += retenu
        if ligne.net < 0:
            ligne.exces = -ligne.net
            ligne.refuser(SOUS_ZERO.format(exces=f"{-ligne.net:.2f}".replace(".", ",")))
            return
        if rappels:
            rappels.regler(ligne)
        if ligne.numero_cnss and not ligne.problemes:
            dus = arrieres.get(agent, [])
            ligne.rattrapages, ligne.reportes = repartir(dus, ligne.net)
        if prets and not ligne.problemes:
            ligne.prets, sans_item = prets.retenir(agent, ligne.net)
            if sans_item:
                role = RoleRubrique(sans_item).label
                ligne.refuser(SANS_RUBRIQUE.format(role=role, jour=fr(mois)))

    def regler(agent: Agent) -> tuple["Reglement | None", list[Element], list[str]]:
        """The final settlement of the agent in this month, its lines and what is missing."""
        reglement = reglements.de(agent.pk) if reglements else None
        if reglement is None:
            return None, [], []
        classement = dernier(classements.get(agent.pk, []), reglement.sortie.date_sortie)
        grade = classement.echelon.grade if classement else None
        return reglement, *reglement.elements(mois, base, grade, montants)

    def sans_service(agent: Agent) -> Prestation:
        """Paid for their final settlement alone, as they were on their last day (final settlement
        D8)."""
        reglement, lignes, manques = regler(agent)
        jour = reglement.sortie.date_sortie
        classement = dernier(classements.get(agent.pk, []), jour)
        anciennete = anciennete_au(agent, jour)
        ligne = Prestation(
            agent=agent, base=base, echelon=classement.echelon if classement else None,
            dernier_jour=jour, jours_service=0, jours_dus=0, effets={}, absences=[],
            annees=anciennete.annees if anciennete else 0,
            famille=Famille(
                au=jour,
                enfants=len(agent.enfants_a_charge(jour, lambda _: limite)),
                epouse=agent.conjoint_a_charge(jour) is not None,
            ),
            scolarite=Scolarite() if mois_scolarite else None,
            problemes=[*manques, *cotisations.problemes],
            numero_cnss=numero(agent, mois),
            reglement=reglement,
        )  # fmt: skip
        if classement is None:
            ligne.problemes.append(SANS_CLASSEMENT.format(jour=fr(jour)))
        if rappels:
            ligne.problemes.extend(rappels.problemes(agent.pk))
        if not ligne.problemes:
            # Nothing on nothing, but the same lines as everyone: the totals are per item.
            ligne.retenues, ligne.patronales = cotisations.calculer(
                Decimal("0.00"), Decimal("0.00"), affilie=True
            )
            solder(ligne, lignes)
        return ligne

    resultat = []
    agents_du_mois = Agent.objects.filter(pk__in=payes).select_related("affiliation_cnss")
    for agent in avec_famille(avec_anciennete(agents_du_mois)):
        if agent.pk not in presents:
            resultat.append(sans_service(agent))
            continue
        jours = presents[agent.pk]
        dus = base - min(len(comptables) - len(jours), base - 1)

        effet_du_jour: dict[date, str] = {}
        lignes = []
        for absence in variables.absences.get(agent.pk, []):
            couverts = [j for j in jours if absence.du <= j <= absence.au]
            if couverts:
                effet_du_jour.update(dict.fromkeys(couverts, absence.effet))
                lignes.append({
                    "type_nom": absence.type_nom,
                    "effet_paie": absence.effet,
                    "du": absence.du,
                    "au": absence.au,
                    "jours": len(couverts),
                })  # fmt: skip
        if agent.pk in variables.jours and len(jours) == len(comptables):
            effets = variables.jours[agent.pk]  # as frozen (variables D3)
        else:
            comptes = {e: Compte(jours=n) for e, n in Counter(effet_du_jour.values()).items()}
            if comptes:
                ajuster(comptes, len(jours), dus)
            effets = {effet: compte.jours for effet, compte in comptes.items()}

        anciennete = anciennete_au(agent, mois)  # none before the hiring date
        annees = anciennete.annees if anciennete else 0
        jour_famille = mois if service.en_service(agent.pk, mois) else jours[0]
        famille = Famille(
            au=jour_famille,
            enfants=len(agent.enfants_a_charge(jour_famille, lambda _: limite)),
            epouse=agent.conjoint_a_charge(jour_famille) is not None,
        )
        dernier_classement = dernier(classements.get(agent.pk, []), jours[-1])
        ligne = Prestation(
            agent=agent,
            base=base,
            echelon=dernier_classement.echelon if dernier_classement else None,
            dernier_jour=jours[-1],
            jours_service=len(jours),
            jours_dus=dus,
            effets=effets,
            absences=lignes,
            annees=annees,
            famille=famille,
            corrections=variables.corrections.get(agent.pk, []),
        )
        ligne.periodes, ligne.problemes = _decouper(
            jours, classements.get(agent.pk, []), montants, base, annees, famille
        )
        if mois_scolarite:
            if famille.enfants and sans_maximum:
                ligne.problemes.append(sans_maximum)
            else:
                ligne.scolarite, manque = _scolarite(
                    famille, classements.get(agent.pk, []), montants, maximum
                )
                # No grade from the first counted day: already told.
                if manque and dernier(classements.get(agent.pk, []), jours[0]):
                    ligne.problemes.append(manque)
        absents = [j for j, effet in effet_du_jour.items() if effet == EffetPaie.NON_REMUNEREE]
        sans_retenue = next(
            (j for j in absents if montants.rubrique(RoleRubrique.ABSENCE, j) is None), None
        )
        if sans_retenue:
            ligne.problemes.append(
                SANS_RUBRIQUE.format(role=RoleRubrique.ABSENCE.label, jour=fr(sans_retenue))
            )
        primes, manque = _primes_interim(
            carriere.jours_interim(agent.pk, jours), classements.get(agent.pk, []), montants
        )
        if manque:
            ligne.problemes.append(manque)
        sans_absence = [j for j in jours if j not in set(absents)]
        retenues = carriere.retenues.get(agent.pk, [])
        sans_item = next(
            (
                j
                for j in sans_absence
                if any(r.du <= j < r.fin for r in retenues)
                and montants.rubrique(RoleRubrique.DECISION, j) is None
            ),
            None,
        )
        if sans_item:
            ligne.problemes.append(
                SANS_RUBRIQUE.format(role=RoleRubrique.DECISION.label, jour=fr(sans_item))
            )
        # A day without a grade is already told by _decouper().
        grades = [
            (j, classement.echelon.grade)
            for j in jours
            if (classement := dernier(classements.get(agent.pk, []), j))
        ]
        elements, manques = tous_les_grades(montants.par_grade, grades, montants, dus, base)
        saisis, fermees = saisies.elements(agent.pk)
        ligne.problemes.extend(manques + fermees)
        minutes = variables.minutes.get(agent.pk, {})
        ligne.problemes.extend(tarif_heures.problemes(minutes))
        ligne.problemes.extend(cotisations.problemes)
        ligne.numero_cnss = numero(agent, famille.au)
        if relecture and agent.pk in affilies:
            tenu = numero(agent, date.max) or SANS_NUMERO
            ligne.numero_cnss = tenu if affilies[agent.pk] else ""
        ligne.reglement, a_regler, manques = regler(agent)
        ligne.problemes.extend(manques)
        if rappels:
            ligne.problemes.extend(rappels.problemes(agent.pk))
        if ligne.problemes:
            ligne.periodes = []
        else:
            _repartir_dus(ligne.periodes, dus)
            _repartir_absences(ligne.periodes, "jours_absence", absents, ligne.jours_absence)
            retenus = [j for j, effet in effet_du_jour.items() if effet in SANS_TRANSPORT]
            _repartir_absences(
                ligne.periodes, "jours_sans_transport", retenus, ligne.jours_sans_transport
            )
            if minutes:
                mensuel = ligne.periodes[0].salaire_mensuel
                ligne.heures = tarif_heures.calculer(minutes, mensuel)
                ligne.taux_horaire = tarif_heures.taux_horaire(mensuel)
            ligne.interims = parts_mensuelles(primes, len(jours), dus, base)
            salaire = ligne.base_cotisations
            perdu = ligne.salaire_base - salaire
            ligne.elements = elements + saisis
            ligne.elements += map(
                Element.du_taux, cotisations.calculer_gains(salaire, ligne.total_brut - perdu)
            )
            brut = ligne.total_brut - perdu
            ligne.elements += map(Element.du_taux, cotisations.calculer_avantages(salaire, brut))
            ligne.retenues, ligne.patronales = cotisations.calculer(
                salaire, brut, affilie=bool(ligne.numero_cnss)
            )
            maximum = max(Decimal(0), salaire - sum(c.montant for c in ligne.retenues))
            ligne.decisions = retenues_decision(
                retenues, ligne.periodes, sans_absence, base, maximum
            )
            if not relecture:
                solder(ligne, a_regler)
            ligne.elements.sort(key=lambda e: (e.rubrique.ordre, e.rubrique.code))
        resultat.append(ligne)
    return resultat
