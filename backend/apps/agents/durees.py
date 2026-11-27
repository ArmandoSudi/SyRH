"""Age and seniority of an agent, computed from dates and never stored (agent summary
page D1 to D3, SOC-07). The alerts (Milestone 4) reuse these functions.

An anniversary that falls on a day the month does not have (29 February in a common
year, 31 April) is reached on the first day of the next month, for age and seniority
alike.
"""

from calendar import monthrange
from datetime import date, timedelta
from typing import NamedTuple

from .models import Agent


class Anciennete(NamedTuple):
    annees: int
    mois: int
    jours: int

    def as_dict(self) -> dict[str, int]:
        return self._asdict()


def ajoute_mois(depart: date, mois: int) -> date:
    """The day `mois` months after `depart`; the first of the next month when that
    month is too short for the day."""
    index = depart.year * 12 + depart.month - 1 + mois
    annee, mois_cible = divmod(index, 12)
    mois_cible += 1
    if depart.day > monthrange(annee, mois_cible)[1]:
        return ajoute_mois(date(annee, mois_cible, 1), 1)
    return date(annee, mois_cible, depart.day)


def _mois_ecoules(depart: date, jour: date) -> int:
    """Completed months from `depart` to `jour` (jour >= depart)."""
    mois = (jour.year - depart.year) * 12 + jour.month - depart.month
    if ajoute_mois(depart, mois) > jour:
        mois -= 1
    return mois


def age_au(naissance: date, jour: date) -> int:
    """Completed years on the day (D2)."""
    if jour < naissance:
        return 0
    return _mois_ecoules(naissance, jour) // 12


def duree(depart: date, fin: date) -> Anciennete:
    """Years, months and days from `depart` to `fin` (fin >= depart)."""
    mois = _mois_ecoules(depart, fin)
    jours = (fin - ajoute_mois(depart, mois)).days
    return Anciennete(mois // 12, mois % 12, jours)


def anciennete_au(agent: Agent, jour: date) -> Anciennete | None:
    """Seniority on the day, from the hiring date (D3).

    It runs to the day while a contract is in force or a later one is signed (gaps
    between contracts count); once the last contract has ended, it stops after its
    last day. None before hiring and without contract. Reads prefetched contracts
    when present. Only validated contracts count (validation workflow D14).
    """
    contrats = agent.validees("contrats")
    debuts = [c.date_debut for c in contrats]
    if not debuts or min(debuts) > jour:
        return None
    fin = jour
    if not any(c.en_vigueur(jour) or c.date_debut > jour for c in contrats):
        fin = min(jour, max(c.date_fin for c in contrats) + timedelta(days=1))
    return duree(min(debuts), fin)
