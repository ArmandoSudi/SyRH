"""Maternity and sick leave: their limit in days, the sick leave cumul, the approval past it and
the month's leave for pay (maternity and sickness D4, D7 to D9). Computed, never stored."""

from dataclasses import asdict, dataclass
from datetime import date, timedelta

from apps.referentiels.models import NatureAbsence, TypeAbsence, UniteDuree
from apps.validations.models import StatutOperation

from .durees import ajoute_mois
from .models import Absence, dernier_jour_service

MOIS_CUMUL = 12
AU_DELA = "Au-delà de {limite} de maladie : {jours}."
UN_JOUR = timedelta(days=1)
NOMBRES = {1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 8: "huit",
           9: "neuf", 10: "dix", 11: "onze", 12: "douze"}  # fmt: skip


def jours_libelle(n: int) -> str:
    return f"{n} jour" if n <= 1 else f"{n} jours"


def limite(type_absence: TypeAbsence, debut: date) -> int:
    """The type's maximum duration in days, counted from a leave's first day (D8)."""
    if type_absence.unite_duree == UniteDuree.MOIS:
        return (ajoute_mois(debut, type_absence.duree_max) - debut).days
    return type_absence.duree_max


def fin_maternite(agent_id: int, type_absence: TypeAbsence, debut: date) -> date:
    """D4: the last day of a maternity leave, or the last day in service when it comes first."""
    fin = debut + timedelta(days=limite(type_absence, debut) - 1)
    service = dernier_jour_service(agent_id, debut)
    return min(fin, service) if service else fin


def limite_libelle(type_absence: TypeAbsence) -> str:
    """« six mois », « 90 jours »."""
    n = type_absence.duree_max
    if type_absence.unite_duree == UniteDuree.MOIS:
        return f"{NOMBRES.get(n, n)} mois"
    return jours_libelle(n)


def debut_periode(jour: date) -> date:
    """The first of the 12 months ending on the day (D7)."""
    return ajoute_mois(jour + UN_JOUR, -MOIS_CUMUL)


def maladies_de(agent_id: int, exclure: int | None = None) -> list[tuple[date, date]]:
    """The first and actual last days of the agent's sick leave, validated or awaiting
    validation (D7), oldest first."""
    rows = (
        Absence.objects.filter(agent_id=agent_id, type__nature=NatureAbsence.MALADIE)
        .comptees()
        .exclude(operation__statut=StatutOperation.BROUILLON)
        .with_fin_effective()
    )
    if exclure:
        rows = rows.exclude(pk=exclure)
    return list(rows.order_by("date_debut").values_list("date_debut", "fin_absence"))


def jours_entre(periodes: list[tuple[date, date]], debut: date, fin: date) -> int:
    """The days of the periods, which never overlap, that fall from debut to fin."""
    return sum(max(0, (min(b, fin) - max(a, debut)).days + 1) for a, b in periodes)


def cumul(periodes: list[tuple[date, date]], jour: date) -> int:
    """The calendar days of sick leave in the 12 months ending on the day (D7)."""
    return jours_entre(periodes, debut_periode(jour), jour)


@dataclass
class Apercu:
    """A sick leave against the limit on its last day (D9, D10)."""

    jours: int
    cumul: int
    limite: int
    limite_libelle: str
    au_dela: int

    def as_dict(self) -> dict:
        return asdict(self)


def apercu(agent_id: int, type_absence: TypeAbsence, debut: date, fin: date,
           exclure: int | None = None) -> Apercu:  # fmt: skip
    """The cumul with a leave from debut to fin, `exclure` (the leave itself, once saved)
    left out of the others."""
    total = cumul([*maladies_de(agent_id, exclure), (debut, fin)], fin)
    maximum = limite(type_absence, debut)
    return Apercu((fin - debut).days + 1, total, maximum, limite_libelle(type_absence),
                  max(0, total - maximum))  # fmt: skip


def approbation_maladie(operation) -> str:
    """D9: the reason a sick leave needs the Direction RH, or "": its cumul passes the limit."""
    raisons = []
    for row in operation.absences.select_related("type").filter(type__nature=NatureAbsence.MALADIE):
        resultat = apercu(row.agent_id, row.type, row.date_debut, row.fin_effective, row.pk)
        if resultat.au_dela:
            raisons.append(AU_DELA.format(limite=resultat.limite_libelle,
                                          jours=jours_libelle(resultat.au_dela)))  # fmt: skip
    return " ".join(raisons)
