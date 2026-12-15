"""Age and seniority of an agent, computed from dates and never stored (agent summary
page D1 to D3, SOC-07). The alerts (Milestone 4) reuse these functions.

An anniversary that falls on a day the month does not have (29 February in a common
year, 31 April) is reached on the first day of the next month, for age and seniority
alike.
"""

from calendar import monthrange
from datetime import date, timedelta
from typing import NamedTuple

from django.db.models import Prefetch

from .models import Agent, Conjoint, Contrat, Enfant, Suspension, validee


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


def avec_anciennete(queryset):
    """The agents with what anciennete_au() reads: contracts, suspensions and their reprise,
    exit. Two queries more, whatever the number of agents."""
    return queryset.select_related("sortie__operation").prefetch_related(
        Prefetch("contrats", queryset=Contrat.objects.select_related("operation")),
        Prefetch(
            "suspensions",
            queryset=Suspension.objects.select_related(
                "type_suspension", "operation", "reprise__operation"
            ),
        ),
    )


def avec_famille(queryset):
    """The agents with what conjoint_a_charge() and enfants_a_charge() read: wives, children
    and the end of their status. Two queries more, whatever the number of agents."""
    return queryset.prefetch_related(
        *(
            Prefetch(nom, queryset=modele.objects.select_related("operation", "fin__operation"))
            for nom, modele in (("conjoints", Conjoint), ("enfants", Enfant))
        )
    )


def limite_enfant(jour: date) -> int | None:
    """The age at which a child is no longer a dependant, read on the day; None when the
    parameter has no value."""
    from apps.referentiels.models import Cle, Parametre, ParametreManquant

    try:
        return Parametre.valeur_au(Cle.AGE_LIMITE_ENFANT, jour)
    except ParametreManquant:
        return None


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


class Motif:
    """Why an agent retires (retirement forecast D2)."""

    AGE = "age"
    CARRIERE = "carriere"
    LABELS = {AGE: "Limite d'âge", CARRIERE: "30 ans de carrière"}


# The marks of the forecast, nearest first (retirement forecast D8, D9).
EN_RETARD = "retard"
ECHEANCES = (3, 6, 12)


class Retraite(NamedTuple):
    """An agent's forecast retirement (retirement forecast D1 to D9): the last day in
    service, its reason, both dates it comes from, and the marks. The career date is
    None while the career is stopped or unknown."""

    date: date
    motif: str
    date_age: date
    date_carriere: date | None
    marque: str | None = None
    carriere_suspendue: bool = False
    donnees_incompletes: bool = False
    date_sortie: date | None = None

    def as_dict(self) -> dict:
        return {**self._asdict(), "motif_nom": Motif.LABELS[self.motif]}


class Seuils(NamedTuple):
    """The retirement age and career length in years, read once for a list (D4)."""

    age: int
    carriere: int

    @classmethod
    def au(cls, jour: date) -> "Seuils":
        """Today's values (D4); raises ParametreManquant with a French message."""
        from apps.referentiels.models import Cle, Parametre

        return cls(Parametre.valeur_au(Cle.AGE_RETRAITE, jour),
                   Parametre.valeur_au(Cle.DUREE_CARRIERE, jour))  # fmt: skip


def veille_anniversaire(depart: date, annees: int) -> date:
    """The day before the `annees`-th anniversary of `depart`: the last day in service
    (D1). An anniversary on 29 February is reached on 1 March in a common year (module
    rule), so the last day is 28 February."""
    return ajoute_mois(depart, 12 * annees) - timedelta(days=1)


def marque(prevue: date, jour: date) -> str | None:
    """« En retard » once the last day has passed; else the smallest of 3, 6, 12 months
    within which it falls (D8, D9)."""
    if prevue < jour:
        return EN_RETARD
    for mois in ECHEANCES:
        if prevue <= ajoute_mois(jour, mois):
            return str(mois)
    return None


def _sortie(agent: Agent):
    """The agent's validated exit whatever its date, or None (select `sortie__operation`
    to read it without a query)."""
    try:
        row = agent.sortie
    except Agent.sortie.RelatedObjectDoesNotExist:
        return None
    return row if validee(row) else None


def retraite_prevue(agent: Agent, jour: date, seuils: Seuils | None = None) -> Retraite | None:
    """The forecast retirement of an agent in service on the day (retirement forecast D1
    to D9, D15), or None once they are out of service (a validated exit before the day).

    The age date is the day before the birthday of the retirement age; the career date
    the day before the career length is reached from the seniority reference date (days
    not counted move it later, D3). The earlier wins, the age on a tie (D2). Age only
    while the career is stopped (D5) or without a contract in force or signed (D6).
    Reads prefetched contracts and suspensions and the selected exit when present.
    """
    sortie = _sortie(agent)
    if sortie is not None and sortie.date_sortie < jour:
        return None
    seuils = seuils or Seuils.au(jour)
    date_age = veille_anniversaire(agent.date_naissance, seuils.age)
    date_carriere, suspendue, incompletes = None, False, False
    anciennete = anciennete_au(agent, jour)
    if anciennete is not None:
        if anciennete.suspendue:
            suspendue = True
        elif anciennete.prochaine_annuite is None:
            incompletes = True  # the last contract has ended
        else:
            date_carriere = veille_anniversaire(anciennete.date_reference, seuils.carriere)
    else:
        debuts = [c.date_debut for c in agent.validees("contrats")]
        if debuts:  # hired on a later day: the career starts then
            date_carriere = veille_anniversaire(min(debuts), seuils.carriere)
        else:
            incompletes = True
    if date_carriere is not None and date_carriere < date_age:
        prevue, motif = date_carriere, Motif.CARRIERE
    else:
        prevue, motif = date_age, Motif.AGE
    return Retraite(prevue, motif, date_age, date_carriere, marque(prevue, jour), suspendue,
                    incompletes, sortie.date_sortie if sortie else None)  # fmt: skip
