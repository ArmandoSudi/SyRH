"""The registry of deadline calculators (alert engine D8).

Each kind of alert registers one calculator under its type's code. The engine gives it the
day of the run and how far ahead to look; it returns the deadlines it finds. Phases 4.2 and
4.3 add their kinds the same way, with a migration creating their TypeAlerte row (D6).
"""

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.db.models import Model, QuerySet


@dataclass(frozen=True)
class Echeance:
    """A deadline: the agent it concerns, the row it is about (a child, a contract...) and
    the day it falls on. An intern's has no agent (interns D12)."""

    agent_id: int | None
    objet: Model
    date: date
    stagiaire_id: int | None = None


@dataclass
class Contexte:
    """What a calculator receives: the day of the run, the horizon in days (the type's
    largest lead time), and where to leave a warning for the run journal (D16)."""

    jour: date
    horizon: int
    avertissements: list[str] = field(default_factory=list)

    @property
    def fin(self) -> date:
        """The last day looked at, included."""
        return self.jour + timedelta(days=self.horizon)

    def avertir(self, message: str) -> None:
        self.avertissements.append(message)


Calculateur = Callable[[Contexte], Iterable[Echeance]]
Libelle = Callable[[Model, date | None], str]

_CALCULATEURS: dict[str, Calculateur] = {}
_LIBELLES: dict[str, Libelle] = {}
_GROUPES: dict[str, tuple[str, ...]] = {}
_OBJETS: dict[str, Callable[[], QuerySet]] = {}


def enregistrer(
    code: str,
    libelle: Libelle | None = None,
    groupes: Iterable[str] = (),
    objets: Callable[[], QuerySet] | None = None,
) -> Callable[[Calculateur], Calculateur]:
    """Decorator registering a calculator under a TypeAlerte code, with how the page names
    the row an alert is about (default: the row's own label), the names of the groups that
    receive its alerts by default (D7), and the queryset that loads those rows with what
    the label reads (so the page reads each kind's rows in one query)."""

    def decorer(calculateur: Calculateur) -> Calculateur:
        if code in _CALCULATEURS and _CALCULATEURS[code] is not calculateur:
            raise ValueError(f"A calculator is already registered for {code!r}")
        _CALCULATEURS[code] = calculateur
        if libelle is not None:
            _LIBELLES[code] = libelle
        _GROUPES[code] = tuple(groupes)
        if objets is not None:
            _OBJETS[code] = objets
        return calculateur

    return decorer


def calculateur(code: str) -> Calculateur | None:
    return _CALCULATEURS.get(code)


def libelle(code: str, objet: Model | None, echeance: date | None = None) -> str:
    """The label of the row an alert is about, by its type's registered function, which
    also receives the alert's due date (a retirement's reason follows from it)."""
    if objet is None:
        return "Objet introuvable"
    fonction = _LIBELLES.get(code)
    return str(objet) if fonction is None else fonction(objet, echeance)


def groupes_par_defaut(code: str) -> tuple[str, ...]:
    return _GROUPES.get(code, ())


def chargements() -> list[QuerySet]:
    """One queryset per model of the registered kinds' rows, for GenericPrefetch."""
    par_modele: dict[type[Model], QuerySet] = {}
    for objets in _OBJETS.values():
        queryset = objets()
        par_modele.setdefault(queryset.model, queryset)
    return list(par_modele.values())


def codes() -> list[str]:
    return sorted(_CALCULATEURS)


@contextmanager
def temporaire(code: str, calculateur: Calculateur) -> Iterator[None]:
    """Register a calculator for the duration of a block (tests)."""
    previous = _CALCULATEURS.get(code)
    _CALCULATEURS[code] = calculateur
    try:
        yield
    finally:
        if previous is None:
            _CALCULATEURS.pop(code, None)
        else:
            _CALCULATEURS[code] = previous
