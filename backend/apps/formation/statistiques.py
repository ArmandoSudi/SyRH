"""Who was trained in a year, for how long, at what cost (specs/2026-12-28-training-statistics).
Nothing is stored: everything is read from the sessions that are over and their enrolments."""

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.db import models
from django.utils import timezone
from openpyxl import Workbook

from apps.agents.models import VALIDEE, Affectation, Agent, Classement
from apps.agents.service import JoursDeService, dernier, par_agent
from apps.core.classeurs import ecrire_entete, ecrire_ligne
from apps.referentiels.models import UniteOrganisationnelle
from apps.social.tarifs_fichier import FOND
from apps.validations.serializers import nom_agent

from .models import VALIDEES, Inscription, Presence, Session

ZERO = Decimal(0)


class Lecture(models.TextChoices):
    SERVICE = "service", "Service"
    SEXE = "sexe", "Sexe"
    CATEGORIE = "categorie", "Catégorie"
    FORMATION = "formation", "Formation"


@dataclass
class Rang:
    cle: str
    nom: str
    effectif: set[int] = field(default_factory=set)
    agents: set[int] = field(default_factory=set)
    participations: int = 0
    heures: int = 0
    cout: Decimal = ZERO

    @property
    def part(self) -> float | None:
        """The agents of the headcount who were trained, in percent (D6)."""
        if not self.effectif:
            return None
        n = len(self.effectif)
        return (2000 * len(self.agents & self.effectif) + n) // (2 * n) / 10


@dataclass
class Statistiques:
    annee: int
    jour: date  # the headcount's
    total: Rang
    lectures: dict[str, list[Rang]]
    inscriptions: list["Suivie"]
    a_saisir: int  # attendances missing (D2)
    sans_cout: int  # sessions (D4)
    sans_participant: Decimal


@dataclass
class Suivie:
    """An enrolment, where it counts."""

    inscription: Inscription
    cout: Decimal | None
    rangs: dict[str, tuple[str, str]]

    @property
    def formee(self) -> bool:
        return self.inscription.presence in (Presence.PRESENT, Presence.PARTIEL)


class Situations:
    """Where each agent is counted on a day: service, sex, category (D5)."""

    def __init__(self, fin: date):
        def historique(rows):
            return par_agent(rows.filter(VALIDEE, date_effet__lte=fin).order_by("date_effet", "pk"))

        self._unites = {u.pk: u for u in UniteOrganisationnelle.objects.all()}
        self._affectations = historique(Affectation.objects.all())
        self._classements = historique(
            Classement.objects.select_related("echelon__grade__categorie")
        )

    def _service(self, unite_id: int) -> UniteOrganisationnelle:
        unite = depart = self._unites[unite_id]
        while unite.type != "service" and unite.parent_id:
            unite = self._unites[unite.parent_id]
        return unite if unite.type == "service" else depart

    def rangs(self, agent: Agent, jour: date) -> dict[str, tuple[str, str]]:
        poste = dernier(self._affectations.get(agent.pk, []), jour)
        classement = dernier(self._classements.get(agent.pk, []), jour)
        service = self._service(poste.unite_id) if poste else None
        categorie = classement.echelon.grade.categorie if classement else None
        return {
            Lecture.SERVICE: (str(service.pk), service.nom) if service else ("", "Sans service"),
            Lecture.SEXE: (agent.sexe, agent.get_sexe_display()),
            Lecture.CATEGORIE: (categorie.code, categorie.nom)
            if categorie
            else ("", "Sans catégorie"),
        }


def _lues(annee: int, aujourdhui: date) -> tuple[list[Session], list[Inscription]]:
    """The sessions of the year that are over, and their validated enrolments (D1)."""
    sessions = list(
        Session.objects.filter(
            date_debut__year=annee, date_fin__lt=aujourdhui, date_annulation__isnull=True
        )
    )
    inscriptions = list(
        Inscription.objects.filter(VALIDEES, session__in=sessions)
        .select_related("agent", "session__formation", "session__organisme", "operation")
        .order_by("session__date_debut", "session", "agent__nom", "agent__pk")
    )
    return sessions, inscriptions


def statistiques(annee: int) -> Statistiques:
    aujourdhui = timezone.localdate()
    jour = min(date(annee, 12, 31), aujourdhui)
    sessions, inscriptions = _lues(annee, aujourdhui)
    places = Counter(i.session_id for i in inscriptions)
    situations = Situations(max(jour, *(s.date_debut for s in sessions), jour))
    lectures: dict[str, dict[str, Rang]] = {lecture: {} for lecture in Lecture.values}
    total = Rang("", "Total")

    def ou(rangs: dict[str, tuple[str, str]]) -> list[Rang]:
        return [total] + [
            lectures[lecture].setdefault(cle, Rang(cle, nom))
            for lecture, (cle, nom) in rangs.items()
        ]

    service = JoursDeService(jour, jour)
    presents = [pk for pk in service.agents if service.en_service(pk, jour)]
    for agent in Agent.objects.in_bulk(presents).values():
        for rang in ou(situations.rangs(agent, jour)):
            rang.effectif.add(agent.pk)

    suivies = []
    for i in inscriptions:
        session = i.session
        cout = session.cout_usd
        rangs = situations.rangs(i.agent, session.date_debut)
        rangs[Lecture.FORMATION] = (str(session.formation_id), session.formation.intitule)
        suivie = Suivie(i, None if cout is None else cout / places[session.pk], rangs)
        suivies.append(suivie)
        for rang in ou(rangs):
            rang.cout += suivie.cout or ZERO
            rang.heures += i.heures or 0
            if suivie.formee:
                rang.participations += 1
                rang.agents.add(i.agent_id)

    seules = [s.cout_usd for s in sessions if s.pk not in places]
    return Statistiques(
        annee=annee,
        jour=jour,
        total=total,
        lectures={nom: _ordonner(rangs.values()) for nom, rangs in lectures.items()},
        inscriptions=suivies,
        a_saisir=sum(not i.presence for i in inscriptions),
        sans_cout=sum(s.cout_usd is None for s in sessions),
        sans_participant=sum((c for c in seules if c), ZERO),
    )


def _ordonner(rangs: Iterable[Rang]) -> list[Rang]:
    """By name, those without a service or a category last."""
    return sorted(rangs, key=lambda r: (r.cle == "", r.nom, r.cle))


# The file (D7).

MESURES: list[tuple[str, Callable[[Rang], object]]] = [
    ("Agents formés", lambda r: len(r.agents)),
    ("Participations", lambda r: r.participations),
    ("Heures", lambda r: r.heures),
    ("Coût (USD)", lambda r: r.cout),
]
EFFECTIF: list[tuple[str, Callable[[Rang], object]]] = [
    ("Effectif", lambda r: len(r.effectif)),
    ("Part formée (%)", lambda r: r.part),
]
DETAIL = {
    "Matricule": 18, "Agent": 34, "Service": 36, "Sexe": 12, "Catégorie": 26, "Formation": 40,
    "Organisme": 34, "Du": 12, "Au": 12, "Présence": 18, "Heures": 9, "Résultat": 18,
    "Coût (USD)": 14,
}  # fmt: skip


def classeur(lues: Statistiques) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for lecture in Lecture:
        ws = wb.create_sheet(f"Par {lecture.label.lower()}")
        mesures = MESURES if lecture == Lecture.FORMATION else [*EFFECTIF, *MESURES]
        ecrire_entete(ws, [(t, FOND) for t in (lecture.label, *(nom for nom, _ in mesures))],
                      lambda t, titre=lecture.label: 40 if t == titre else 16)  # fmt: skip
        ws.freeze_panes = "B2"
        for n, rang in enumerate([*lues.lectures[lecture], lues.total], start=2):
            ecrire_ligne(ws, n, (rang.nom, *(lire(rang) for _, lire in mesures)))
    ws = wb.create_sheet("Participations")
    ecrire_entete(ws, [(t, FOND) for t in DETAIL], DETAIL.get)
    ws.freeze_panes = "A2"
    for n, suivie in enumerate(lues.inscriptions, start=2):
        i, session = suivie.inscription, suivie.inscription.session
        service, sexe, categorie = (
            suivie.rangs[lecture][1]
            for lecture in (Lecture.SERVICE, Lecture.SEXE, Lecture.CATEGORIE)
        )
        ecrire_ligne(ws, n, (
            i.agent.matricule, nom_agent(i.agent), service, sexe, categorie,
            session.formation.intitule, session.organisme.nom, session.date_debut,
            session.date_fin, i.get_presence_display() or "À saisir", i.heures,
            i.get_resultat_display(), suivie.cout,
        ))  # fmt: skip
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
