"""Age and seniority of an agent, computed from dates and never stored (agent summary
page D1 to D3, SOC-07). The alerts (Milestone 4) reuse these functions.

An anniversary that falls on a day the month does not have (29 February in a common
year, 31 April) is reached on the first day of the next month, for age and seniority
alike.
"""

from calendar import monthrange
from datetime import date, timedelta
from typing import NamedTuple

from .models import Agent, validee


class Anciennete(NamedTuple):
    """Seniority on a day (agent summary D3), net of the suspensions that do not count
    (seniority D2 to D7): the days taken out, the reference date it runs from, the next
    annuité, or none while it is stopped."""

    annees: int
    mois: int
    jours: int
    jours_non_comptes: int = 0
    date_reference: date | None = None
    prochaine_annuite: date | None = None
    suspendue: bool = False

    def as_dict(self) -> dict:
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


def _reprise_validee(periode):
    try:
        reprise = periode.reprise
    except periode._meta.model.reprise.RelatedObjectDoesNotExist:
        return None
    return reprise if validee(reprise) else None


def periodes_non_comptees(agent: Agent) -> list[tuple[date, date | None]]:
    """The periods that stop seniority (seniority D2, D3): each validated suspension of a
    type that does not count, from its first day to the day before its validated renewal,
    or for the chain's last period to the day before its validated reprise; None when it
    is still in progress. Reads prefetched suspensions when present."""
    periodes = agent.validees("suspensions")
    suivantes = {p.renouvelle_id: p for p in periodes if p.renouvelle_id}
    result = []
    for periode in periodes:
        if periode.type_suspension.compte_anciennete:
            continue
        suivante = suivantes.get(periode.pk)
        if suivante is not None:
            fin = suivante.date_debut - timedelta(days=1)
        else:
            reprise = _reprise_validee(periode)
            fin = reprise.date_reprise - timedelta(days=1) if reprise else None
        result.append((periode.date_debut, fin))
    return result


def anciennete_au(agent: Agent, jour: date) -> Anciennete | None:
    """Seniority on the day, from the hiring date (D3), net of the suspensions that do not
    count (seniority D2 to D7). The 30-year career is the same measure (D8).

    It runs to the day while a contract is in force or a later one is signed (gaps
    between contracts count); once the last contract has ended, it stops after its
    last day. The days of periodes_non_comptees() between the hiring date and that end
    move the reference date forward. None before hiring and without contract. Reads
    prefetched contracts and suspensions when present. Only validated rows count
    (validation workflow D14).
    """
    contrats = agent.validees("contrats")
    debuts = [c.date_debut for c in contrats]
    if not debuts or min(debuts) > jour:
        return None
    engagement = min(debuts)
    fin = jour
    sous_contrat = any(c.en_vigueur(jour) or c.date_debut > jour for c in contrats)
    if not sous_contrat:
        fin = min(jour, max(c.date_fin for c in contrats) + timedelta(days=1))
    # Exit D10: seniority stops after the last day in service.
    sortie = agent.sortie_au(jour)
    if sortie is not None:
        fin = min(fin, sortie.date_sortie + timedelta(days=1))
        sous_contrat = False
    retranches, suspendue = 0, False
    for debut, dernier in periodes_non_comptees(agent):
        fin_periode = fin if dernier is None else min(fin, dernier + timedelta(days=1))
        retranches += max(0, (fin_periode - max(debut, engagement)).days)
        if debut <= jour and (dernier is None or jour <= dernier):
            suspendue = True
    reference = engagement + timedelta(days=retranches)
    base = duree(reference, fin) if reference <= fin else Anciennete(0, 0, 0)
    prochaine = None
    if sous_contrat and not suspendue:
        prochaine = ajoute_mois(reference, 12 * (base.annees + 1))
    return Anciennete(base.annees, base.mois, base.jours, retranches, reference, prochaine,
                      suspendue and sous_contrat)  # fmt: skip


def carriere_au(agent: Agent, jour: date) -> Anciennete | None:
    """The career length counted toward the 30 years: the same measure as seniority (Q3,
    seniority D8). Phase 3.7 reads it."""
    return anciennete_au(agent, jour)
