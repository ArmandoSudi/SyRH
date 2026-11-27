"""Dependants' deadlines (end of dependant status D9, D14, ADM-16).

A child stops being a dependant the day it reaches the age limit; until phase 4.4
notifies it, the dashboard lists the children who reach it soon.
"""

from datetime import date, timedelta

from django.db.models import Exists, OuterRef

from apps.referentiels.models import Cle, Parametre, ParametreManquant

from .durees import ajoute_mois
from .models import VALIDEE, Enfant, FinDependance


def limite_au(jour: date) -> int | None:
    """The age limit of children on a day, or None without a value (D9)."""
    try:
        return Parametre.valeur_au(Cle.AGE_LIMITE_ENFANT, jour)
    except ParametreManquant:
        return None


def date_limite(naissance: date, limite: int | None) -> date | None:
    """The day a child born on `naissance` reaches the limit, or None."""
    return ajoute_mois(naissance, 12 * limite) if limite is not None else None


def echeances_enfants(jour: date, jours: int) -> list[tuple[Enfant, date]]:
    """The children in force on `jour` who reach the limit within `jours` days, soonest
    first, each with that day (D14)."""
    limite = limite_au(jour)
    if limite is None:
        return []
    fin_validee = FinDependance.objects.filter(enfant=OuterRef("pk"), date_fin__lte=jour).filter(
        VALIDEE
    )
    # Born after jour - limit years (still under it), at most jour + jours - limit years.
    rows = (
        Enfant.objects.filter(VALIDEE)
        .exclude(Exists(fin_validee))
        .filter(
            date_naissance__gt=ajoute_mois(jour, -12 * limite),
            date_naissance__lte=ajoute_mois(jour + timedelta(days=jours), -12 * limite),
        )
        .select_related("agent")
        .order_by("date_naissance", "id")
    )
    result = [(row, date_limite(row.date_naissance, limite)) for row in rows]
    fin = jour + timedelta(days=jours)
    return [(row, jour_limite) for row, jour_limite in result if jour < jour_limite <= fin]
