"""Annual leave: days earned, taken, carried over and the balance (annual leave D3 to D10,
ADM-04). Computed from the contracts, suspensions, absences and parameters; never stored.

- A leave day is a working day, Monday to Friday, that is not a public holiday (D3); only the
  absences whose type counts against leave count, validated or awaiting validation, to their
  actual end; each day belongs to its calendar year (D4).
- A year earns `jours_conge_mois` days per whole month of service, measured as seniority, plus
  one day per `anciennete_conge` years of seniority reached on 31 December, in proportion to
  the months (D5, D6). The parameters are those open on 1 January of the year.
- The days left on 31 December are carried into the next year, taken first, and lost on its
  31 December; a negative balance carries as negative (D8).
- The opening balance replaces the carry into its year; nothing before it is computed (D10).
  Without one, the history starts in the year of the first contract, or of the first value of
  the parameter if later.
"""

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Prefetch

from apps.referentiels.models import Cle, JourFerie, Parametre, ParametreManquant
from apps.validations.models import StatutOperation

from .durees import anciennete_au
from .models import Absence, Agent, Contrat, SoldeConge, StatutAbsence, Suspension, validee

ATTENTE = (StatutAbsence.SOUMISE, StatutAbsence.A_APPROUVER)
ZERO = Decimal(0)


def jours_ouvres(debut: date, fin: date, feries: set[date] | None = None) -> int:
    """Monday to Friday days from debut to fin, both included, that are not holidays (D3)."""
    if fin < debut:
        return 0
    if feries is None:
        feries = JourFerie.objects.dates(debut, fin)
    jours, jour = 0, debut
    while jour <= fin:
        if jour.weekday() < 5 and jour not in feries:
            jours += 1
        jour += timedelta(days=1)
    return jours


def agent_pour_conges(pk: int) -> Agent:
    """The agent with what seniority reads: contracts, suspensions and their reprise, exit."""
    return (
        Agent.objects.select_related("sortie__operation")
        .prefetch_related(
            Prefetch("contrats", queryset=Contrat.objects.select_related("operation")),
            Prefetch(
                "suspensions",
                queryset=Suspension.objects.select_related(
                    "type_suspension", "operation", "reprise__operation"
                ),
            ),
        )  # fmt: skip
        .get(pk=pk)
    )


def conges_de(agent_id: int, exclure: int | None = None) -> list[Absence]:
    """The agent's leave that counts (D3): types counting against leave, validated or awaiting
    validation, oldest first, each with `statut` annotated."""
    rows = (
        Absence.objects.filter(agent_id=agent_id, type__compte_conge=True)
        .comptees()
        .exclude(operation__statut=StatutOperation.BROUILLON)
        .with_statut()
        .select_related("type", "operation")
        .order_by("date_debut", "pk")
    )
    if exclure:
        rows = rows.exclude(pk=exclure)
    return list(rows)


def par_annee(debut: date, fin: date, feries: set[date]) -> dict[int, int]:
    """The working days of a leave in each calendar year it touches (D4)."""
    result: dict[int, int] = {}
    for annee in range(debut.year, fin.year + 1):
        a, b = max(debut, date(annee, 1, 1)), min(fin, date(annee, 12, 31))
        jours = jours_ouvres(a, b, feries)
        if jours:
            result[annee] = jours
    return result


def _mois(agent: Agent, jour: date) -> int:
    """Whole months of seniority on a day (0 before hiring)."""
    anciennete = anciennete_au(agent, jour)
    return 0 if anciennete is None else anciennete.annees * 12 + anciennete.mois


def _parametre(cle: str, annee: int) -> int | None:
    try:
        return Parametre.valeur_au(cle, date(annee, 1, 1))
    except ParametreManquant:
        return None


@dataclass
class Droit:
    """What a year earns (D5 to D7): to a day, and for the whole year."""

    mois: int = 0
    acquis: int = 0
    mois_annee: int = 0
    droit: int = 0
    bonus: int = 0


def droit(agent: Agent, annee: int, jour: date | None = None) -> Droit:
    """The days a year earns to `jour` (default: its end) and for the whole year (D5 to D7)."""
    par_mois = _parametre(Cle.JOURS_CONGE_MOIS, annee)
    if par_mois is None:
        return Droit()
    debut, fin = date(annee, 1, 1), date(annee + 1, 1, 1)
    depart = _mois(agent, debut)
    # Seniority moves by days across a suspension: a month may dip, never below nothing.
    mois_annee = max(0, _mois(agent, fin) - depart)
    limite = fin if jour is None else min(fin, jour + timedelta(days=1))
    mois = max(0, _mois(agent, limite) - depart) if limite > debut else 0
    pas = _parametre(Cle.ANCIENNETE_CONGE, annee)
    anciennete = anciennete_au(agent, fin)
    bonus = anciennete.annees // pas if anciennete and pas else 0

    def jours(n: int) -> int:
        return n * par_mois + bonus * n // 12

    return Droit(mois, jours(mois), mois_annee, jours(mois_annee), bonus)


@dataclass
class AnneeConge:
    """One year of an agent's leave (D9, D14). The days lost are those of the carry not taken
    by 31 December, as things stand."""

    annee: int
    report: Decimal = ZERO
    report_initial: bool = False
    mois: int = 0
    acquis: int = 0
    mois_annee: int = 0
    droit: int = 0
    bonus: int = 0
    pris: int = 0
    en_attente: int = 0
    perdus: Decimal = ZERO
    solde: Decimal = ZERO
    conges: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        data = asdict(self)
        for key in ("report", "perdus", "solde"):
            data[key] = float(data[key])
        return data


def _report_suivant(report: Decimal, droit_annee: int, pris: int) -> tuple[Decimal, Decimal]:
    """D8: the carry into the next year and the carried days lost, from a year's carry, its
    whole entitlement and its days taken (pending ones included)."""
    if report > 0:
        utilises = min(report, Decimal(pris))
        return Decimal(droit_annee) - (pris - utilises), report - utilises
    return Decimal(droit_annee) + report - pris, ZERO


def historique(agent: Agent, jour: date, exclure: int | None = None) -> list[AnneeConge]:
    """The agent's leave years from the start of the history to the year of `jour`, the last
    one measured on `jour` (D7 to D10); empty without a validated contract. `exclure` leaves
    one absence out (a leave being submitted, D11)."""
    debuts = [c.date_debut for c in agent.validees("contrats")]
    if not debuts:
        return []
    solde_initial = SoldeConge.objects.filter(agent=agent).select_related("operation").first()
    if solde_initial is not None and validee(solde_initial):
        depart, report, initial = solde_initial.annee, Decimal(solde_initial.jours), True
    else:
        premier = Parametre.objects.filter(cle=Cle.JOURS_CONGE_MOIS).order_by("date_ouverture")
        ouverture = premier.values_list("date_ouverture", flat=True).first()
        depart = max(min(debuts).year, ouverture.year if ouverture else jour.year)
        report, initial = ZERO, False
    if depart > jour.year:
        return []
    conges = conges_de(agent.pk, exclure)
    fin = max([jour, *(c.fin_effective for c in conges)])
    feries = JourFerie.objects.dates(date(depart, 1, 1), fin)
    jours: dict[int, list[tuple[Absence, int]]] = {}
    for conge in conges:
        for annee, n in par_annee(conge.date_debut, conge.fin_effective, feries).items():
            jours.setdefault(annee, []).append((conge, n))
    annees = []
    for annee in range(depart, jour.year + 1):
        d = droit(agent, annee, jour if annee == jour.year else None)
        lignes = jours.get(annee, [])
        pris = sum(n for c, n in lignes if c.statut == StatutAbsence.VALIDEE)
        attente = sum(n for c, n in lignes if c.statut in ATTENTE)
        suivant, perdus = _report_suivant(report, d.droit, pris + attente)
        acquis = d.acquis if annee == jour.year else d.droit
        annees.append(AnneeConge(
            annee=annee, report=report, report_initial=initial and annee == depart,
            mois=d.mois if annee == jour.year else d.mois_annee, acquis=acquis,
            mois_annee=d.mois_annee, droit=d.droit, bonus=d.bonus, pris=pris,
            en_attente=attente, perdus=perdus, solde=report + acquis - pris - attente,
            conges=[_conge_json(c, n) for c, n in lignes],
        ))  # fmt: skip
        report = suivant
    return annees


def _conge_json(conge: Absence, jours: int) -> dict:
    return {
        "id": conge.pk,
        "type_nom": conge.type.nom,
        "date_debut": conge.date_debut.isoformat(),
        "date_fin": conge.date_fin.isoformat(),
        "fin_effective": conge.fin_effective.isoformat(),
        "statut": conge.statut,
        "jours": jours,
    }


def annee_conge(agent: Agent, annee: int, jour: date) -> AnneeConge | None:
    """A year of the agent's leave: a past year as it closed, the current year on `jour`, a
    coming year as it opens (D14); None before the history starts."""
    mesure = jour if annee == jour.year else date(annee, 12, 31)
    if annee > jour.year:
        mesure = date(annee, 1, 1)
    annees = historique(agent, mesure)
    return annees[-1] if annees and annees[-1].annee == annee else None


def solde(agent: Agent, jour: date, exclure: int | None = None) -> Decimal | None:
    """The balance on a day (D9), the absence `exclure` left out; None without history."""
    annees = historique(agent, jour, exclure)
    return annees[-1].solde if annees else None


AU_DELA = "Au-delà du solde : {jours}."


def jours_libelle(jours: Decimal | int) -> str:
    """« 1 jour », « 2,5 jours »."""
    valeur = Decimal(jours).normalize()
    texte = f"{valeur:f}".replace(".", ",")
    return f"{texte} jour" if abs(valeur) <= 1 else f"{texte} jours"


@dataclass
class Apercu:
    """A leave against the balance on its first day (D11, D12, D15)."""

    jours: int
    solde: Decimal | None
    solde_apres: Decimal | None
    au_dela: Decimal

    def as_dict(self) -> dict:
        def num(v):
            return None if v is None else float(v)

        return {"jours": self.jours, "solde": num(self.solde), "solde_apres": num(self.solde_apres),
                "au_dela": float(self.au_dela)}  # fmt: skip


def apercu(agent: Agent, debut: date, fin: date, exclure: int | None = None) -> Apercu:
    """The working days of a leave from debut to fin and the balance on its first day, the
    agent's other leave counted and `exclure` (the leave itself, once saved) left out."""
    jours = jours_ouvres(debut, fin)
    reste = solde(agent, debut, exclure)
    if reste is None:
        return Apercu(jours, None, None, ZERO)
    apres = reste - jours
    return Apercu(jours, reste, apres, max(ZERO, -apres) if jours else ZERO)


def approbation_conge(operation) -> str:
    """D11: the reason a leave needs the Direction RH, or "": its working days exceed the
    balance on its first day."""
    raisons = []
    for row in operation.absences.select_related("type").filter(type__compte_conge=True):
        resultat = apercu(agent_pour_conges(row.agent_id), row.date_debut, row.fin_effective,
                          exclure=row.pk)  # fmt: skip
        if resultat.au_dela > 0:
            raisons.append(AU_DELA.format(jours=jours_libelle(resultat.au_dela)))
    return " ".join(raisons)
