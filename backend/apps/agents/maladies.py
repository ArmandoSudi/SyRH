"""Maternity and sick leave: their longest duration in days (maternity and sickness D4, D8)."""

from datetime import date

from apps.referentiels.models import TypeAbsence, UniteDuree

from .durees import ajoute_mois


def limite(type_absence: TypeAbsence, debut: date) -> int:
    """The type's maximum duration in days, counted from a leave's first day (D8)."""
    if type_absence.unite_duree == UniteDuree.MOIS:
        return (ajoute_mois(debut, type_absence.duree_max) - debut).days
    return type_absence.duree_max
