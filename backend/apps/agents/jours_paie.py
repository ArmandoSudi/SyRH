"""The days of absence that change pay, per month, agent and effect (days of absence for pay
D1 to D6, ADM-01, ADM-07). Computed from the validated absences; nothing is entered twice.

- Only the absences whose type changes pay count, to their actual end (D1, D2).
- A counted day is a day from Monday to Saturday that is not a public holiday (D3).
- An agent absent on every counted day of the month counts `jours_base_paie` days; otherwise
  their days, at most one less than that base (D4). The difference goes to the effect with the
  most days (D5). The parameter is the one open on the month's first day (D6).
"""

import calendar
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta

from apps.referentiels.models import Cle, EffetPaie, JourFerie, Parametre

from .formations import hors_formation, periodes, sans_solde
from .models import VALIDEE, Absence, Affectation

# From the heaviest on pay to the lightest: the order of a tie (D5) and of the columns.
EFFETS = (
    EffetPaie.NON_REMUNEREE,
    EffetPaie.RETENUE_SALAIRE,
    EffetPaie.TRANSPORT_RETENU,
)


@dataclass
class Compte:
    """One agent's days of one effect in one month, with the absences behind them."""

    jours: int = 0
    calendaires: int = 0
    absences: list[dict] = field(default_factory=list)


# Month (its first day) -> agent id -> effect -> days.
Decompte = dict[date, dict[int, dict[str, Compte]]]


def fin_du_mois(debut: date) -> date:
    return debut.replace(day=calendar.monthrange(debut.year, debut.month)[1])


def mois_suivant(debut: date) -> date:
    return fin_du_mois(debut) + timedelta(days=1)


def mois_entre(premier: date, dernier: date) -> Iterator[date]:
    mois = premier
    while mois <= dernier:
        yield mois
        mois = mois_suivant(mois)


def jours_comptes(debut: date, fin: date, feries: Iterable[date]) -> int:
    """Monday to Saturday days from debut to fin, both included, that are not holidays (D3)."""
    jours = (debut + timedelta(days=n) for n in range((fin - debut).days + 1))
    return sum(1 for jour in jours if jour.weekday() < 6 and jour not in feries)


def ajuster(comptes: dict[str, Compte], comptables: int, base: int) -> None:
    """D4, D5: the total of a fully absent agent is the base; a day worked is a day paid."""
    total = sum(compte.jours for compte in comptes.values())
    voulu = base if total >= comptables else min(total, base - 1)
    if voulu != total:
        # max() keeps the first of a tie, the heaviest effect.
        effet = max((e for e in EFFETS if e in comptes), key=lambda e: comptes[e].jours)
        comptes[effet].jours += voulu - total


def absences_paie(debut: date, fin: date):
    """The validated absences that change pay and touch the period, with their actual end in
    `fin_absence` (D1, D2)."""
    return (
        Absence.objects.filter(VALIDEE, type__effet_paie__in=EFFETS, date_debut__lte=fin)
        .filter(date_annulation__isnull=True)
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .select_related("type")
        .order_by("date_debut", "pk")
    )


def periodes_paie(debut: date, fin: date) -> Iterator[tuple[Absence, date, date]]:
    """These absences within the period, without the days of training of an unpaid one (training
    and absences D2)."""
    rows = list(absences_paie(debut, fin))
    agents = {row.agent_id for row in rows if sans_solde(row.type)}
    formations = periodes(debut, fin, agents) if agents else {}
    for row in rows:
        du, au = max(row.date_debut, debut), min(row.fin_absence, fin)
        suivies = formations.get(row.agent_id, []) if sans_solde(row.type) else []
        for periode in hors_formation(du, au, suivies):
            yield row, *periode


def decompte(premier: date, dernier: date) -> Decompte:
    """The days of every month from `premier` to `dernier`, two first days of a month."""
    fin = fin_du_mois(dernier)
    feries = JourFerie.objects.dates(premier, fin)
    rows = periodes_paie(premier, fin)
    resultat: Decompte = {mois: {} for mois in mois_entre(premier, dernier)}
    for row, debut_periode, fin_periode in rows:
        for mois in mois_entre(debut_periode.replace(day=1), fin_periode.replace(day=1)):
            du, au = max(debut_periode, mois), min(fin_periode, fin_du_mois(mois))
            compte = (
                resultat[mois]
                .setdefault(row.agent_id, {})
                .setdefault(row.type.effet_paie, Compte())
            )
            compte.jours += jours_comptes(du, au, feries)
            compte.calendaires += (au - du).days + 1
            compte.absences.append(
                {"type_nom": row.type.nom, "du": du.isoformat(), "au": au.isoformat()}
            )
    for mois, agents in resultat.items():
        if agents:
            base = Parametre.valeur_au(Cle.JOURS_BASE_PAIE, mois)
            comptables = jours_comptes(mois, fin_du_mois(mois), feries)
            for comptes in agents.values():
                ajuster(comptes, comptables, base)
    return resultat


def unites_au(agents: Iterable[int], jour: date) -> dict[int, int]:
    """Each agent's unit on a day, by their validated assignment."""
    rows = (
        Affectation.objects.filter(VALIDEE, agent_id__in=set(agents), date_effet__lte=jour)
        .order_by("date_effet", "pk")
        .values_list("agent_id", "unite_id")
    )
    return dict(rows)
