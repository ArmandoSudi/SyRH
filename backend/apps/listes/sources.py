"""What a list can be made of (D1 to D4): the sources, their columns, how each is read.

A column added here is offered to whoever opens Agents, unless it names a permission: nothing about
pay, care or sanctions (D2).
"""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import date
from functools import cached_property

from django.db import models
from django.db.models import Prefetch

from apps.agents.durees import (
    Seuils,
    anciennete_au,
    duree,
    limite_enfant,
    retraite_prevue,
)
from apps.agents.models import (
    VALIDEE,
    Absence,
    Affectation,
    Agent,
    Classement,
    Conjoint,
    Contrat,
    Enfant,
    StatutAgent,
    Suspension,
    fin_de,
    validee,
)
from apps.formation.models import VALIDEES, Inscription
from apps.referentiels.models import ParametreManquant, UniteOrganisationnelle

COORDONNEES = "agents.view_coordonnees"


class Nature(models.TextChoices):
    TEXTE = "texte", "Texte"
    CHOIX = "choix", "Choix"
    DATE = "date", "Date"
    NOMBRE = "nombre", "Nombre"


@dataclass(frozen=True)
class Demande:
    """When a list is read: a day, or a period, both ends included."""

    jour: date
    du: date
    au: date


@dataclass(frozen=True)
class Colonne:
    cle: str
    libelle: str
    lire: Callable
    nature: str = Nature.TEXTE
    largeur: int = 22
    permission: str = ""


@dataclass(frozen=True)
class Source:
    cle: str
    libelle: str
    periode: bool
    colonnes: tuple[Colonne, ...]
    lignes: Callable[[Demande], Iterable]

    def permises(self, user) -> dict[str, Colonne]:
        return {c.cle: c for c in self.colonnes if not c.permission or user.has_perm(c.permission)}


class Contexte:
    """What every row needs, read once."""

    def __init__(self, jour: date):
        self.unites = {u.pk: u for u in UniteOrganisationnelle.objects.select_related("site")}
        try:
            self.seuils = Seuils.au(jour)
        except ParametreManquant:
            self.seuils = None
        limite = limite_enfant(jour)
        self.limite_enfant = lambda _: limite

    def ancetre(self, unite_id: int, niveau: str) -> str:
        """The name of the unit of this type the unit belongs to, itself included."""
        unite = self.unites.get(unite_id)
        while unite is not None and unite.type != niveau:
            unite = self.unites.get(unite.parent_id)
        return unite.nom if unite else ""


@dataclass
class Fiche:
    """An agent on a day, and the row itself for the sources that have one."""

    agent: Agent
    jour: date
    contexte: Contexte
    ligne: object = None

    @cached_property
    def sortie(self):
        return self.agent.sortie_au(self.jour)

    @cached_property
    def _jour_poste(self) -> date:
        """After an exit, the last day in service."""
        return self.sortie.date_sortie if self.sortie else self.jour

    @cached_property
    def affectation(self):
        return self.agent.affectation_au(self._jour_poste)

    @cached_property
    def grade(self):
        classement = self.agent.classement_au(self._jour_poste)
        return classement and classement.echelon.grade

    @cached_property
    def contrat(self):
        return self.agent.contrat_au(self._jour_poste)

    @cached_property
    def retraite(self):
        en_service = self.statut in (StatutAgent.ACTIF, StatutAgent.DETACHE,
                                     StatutAgent.EN_DISPONIBILITE)  # fmt: skip
        if not (self.contexte.seuils and en_service):
            return None
        return retraite_prevue(self.agent, self.jour, self.contexte.seuils)

    @cached_property
    def statut(self) -> str:
        return self.agent.statut_au(self.jour)

    @cached_property
    def enfants(self) -> list[Enfant]:
        """The dependent children."""
        return self.agent.enfants_a_charge(self.jour, self.contexte.limite_enfant)

    @property
    def coordonnees(self):
        return getattr(self.agent, "coordonnees", None)

    def unite(self, niveau: str) -> str:
        return self.contexte.ancetre(self.affectation.unite_id, niveau) if self.affectation else ""


def nom_complet(personne) -> str:
    return " ".join(filter(None, (personne.nom, personne.postnom, personne.prenom)))


def age(naissance: date, jour: date) -> int | None:
    return duree(naissance, jour).annees if naissance <= jour else None


def _agents():
    """The agents with all their fiches read, in a fixed number of queries."""

    def histoire(modele, *lies):
        return modele.objects.select_related("operation", *lies)

    return (
        Agent.objects.select_related("sortie__operation", "sortie__motif", "coordonnees")
        .prefetch_related(
            Prefetch("contrats", histoire(Contrat, "type_contrat").order_by("date_debut")),
            Prefetch("affectations",
                     histoire(Affectation, "unite", "fonction").order_by("date_effet")),
            Prefetch("classements",
                     histoire(Classement, "echelon__grade__categorie").order_by("date_effet")),
            Prefetch("suspensions", histoire(Suspension, "type_suspension", "reprise__operation")),
            Prefetch("conjoints", histoire(Conjoint, "fin__operation")),
            Prefetch("enfants", histoire(Enfant, "fin__operation")),
        )
        .order_by("nom", "postnom", "prenom", "pk")
    )  # fmt: skip


def _fiches(demande: Demande) -> Iterator[Fiche]:
    contexte = Contexte(demande.jour)
    for agent in _agents():
        yield Fiche(agent, demande.jour, contexte)


def _rattacher(rows: Iterable, jour: Callable[[object], date], demande: Demande) -> Iterator[Fiche]:
    """The rows of an agent-owned model, each with its agent on its own day (D4)."""
    rows = list(rows)
    contexte = Contexte(demande.jour)
    agents = {a.pk: a for a in _agents().filter(pk__in={r.agent_id for r in rows})}
    for row in rows:
        yield Fiche(agents[row.agent_id], jour(row), contexte, row)


D, N, C = Nature.DATE, Nature.NOMBRE, Nature.CHOIX

IDENTITE = (
    Colonne("matricule", "Matricule", lambda f: f.agent.matricule, largeur=18),
    Colonne("agent", "Agent", lambda f: nom_complet(f.agent), largeur=32),
    Colonne("sexe", "Sexe", lambda f: f.agent.get_sexe_display(), C, 11),
)
POSTE = (
    Colonne("direction", "Direction", lambda f: f.unite("direction"), C, 32),
    Colonne("service", "Service", lambda f: f.unite("service"), C, 32),
    Colonne("unite", "Unité d'affectation", lambda f: f.affectation and f.affectation.unite.nom,
            C, 32),
    Colonne("fonction", "Fonction", lambda f: f.affectation and f.affectation.fonction.nom, C, 28),
    Colonne("categorie", "Catégorie", lambda f: f.grade and f.grade.categorie.nom, C, 26),
    Colonne("grade", "Grade", lambda f: f.grade and f.grade.nom, C, 28),
)  # fmt: skip


def _site(f: Fiche) -> str:
    unite = f.affectation and f.contexte.unites.get(f.affectation.unite_id)
    return unite.site.nom if unite else ""


def _coordonnee(cle: str, libelle: str, largeur: int = 22) -> Colonne:
    return Colonne(cle, libelle, lambda f: getattr(f.coordonnees, cle, ""), largeur=largeur,
                   permission=COORDONNEES)  # fmt: skip


AGENTS = Source("agents", "Agents", False, (
    *IDENTITE,
    Colonne("nom", "Nom", lambda f: f.agent.nom),
    Colonne("postnom", "Postnom", lambda f: f.agent.postnom),
    Colonne("prenom", "Prénom", lambda f: f.agent.prenom),
    Colonne("date_naissance", "Date de naissance", lambda f: f.agent.date_naissance, D, 14),
    Colonne("age", "Âge", lambda f: age(f.agent.date_naissance, f.jour), N, 8),
    Colonne("lieu_naissance", "Lieu de naissance", lambda f: f.agent.lieu_naissance),
    Colonne("nationalite", "Nationalité", lambda f: f.agent.nationalite, C, 16),
    *POSTE,
    Colonne("site", "Site", _site, C),
    Colonne("echelon", "Échelon",
            lambda f: (c := f.agent.classement_au(f._jour_poste)) and c.echelon.numero, N, 10),
    Colonne("statut", "Statut", lambda f: StatutAgent(f.statut).label, C, 20),
    Colonne("type_contrat", "Type de contrat",
            lambda f: f.contrat and f.contrat.type_contrat.nom, C, 26),
    Colonne("fin_contrat", "Fin du contrat", lambda f: f.contrat and f.contrat.date_fin, D, 14),
    Colonne("fin_essai", "Fin de la période d'essai",
            lambda f: f.contrat and f.contrat.fin_periode_essai, D, 14),
    Colonne("date_engagement", "Date d'engagement", lambda f: f.agent.date_engagement, D, 14),
    Colonne("anciennete", "Ancienneté (années)",
            lambda f: (a := anciennete_au(f.agent, f.jour)) and a.annees, N, 12),
    Colonne("retraite", "Retraite prévue le", lambda f: f.retraite and f.retraite.date, D, 14),
    Colonne("date_sortie", "Date de sortie", lambda f: f.sortie and f.sortie.date_sortie, D, 14),
    Colonne("motif_sortie", "Motif de sortie", lambda f: f.sortie and f.sortie.motif.nom, C),
    Colonne("marie", "Conjoint à charge",
            lambda f: "Oui" if f.agent.conjoint_a_charge(f.jour) else "Non", C, 12),
    Colonne("enfants", "Enfants à charge",
            lambda f: len(f.enfants), N, 12),
    _coordonnee("telephone", "Téléphone", 18),
    _coordonnee("courriel", "Courriel", 30),
    _coordonnee("adresse", "Adresse", 34),
    _coordonnee("commune", "Commune"),
    _coordonnee("ville", "Ville"),
), _fiches)  # fmt: skip


# Dependants.


def _dependants(demande: Demande) -> Iterator[Fiche]:
    for fiche in _fiches(demande):
        jour = fiche.jour
        for conjoint in fiche.agent.validees("conjoints"):
            if conjoint.date_mariage <= jour:
                yield replace(fiche, ligne=conjoint)
        for enfant in sorted(fiche.agent.validees("enfants"), key=lambda e: e.date_naissance):
            if enfant.date_naissance <= jour:
                yield replace(fiche, ligne=enfant)


def _a_charge(f: Fiche) -> str:
    dependant = f.ligne
    if isinstance(dependant, Conjoint):
        charge = f.agent.conjoint_a_charge(f.jour) == dependant
    else:
        charge = dependant in f.enfants
    return "Oui" if charge else "Non"


def _fin(f: Fiche):
    fin = fin_de(f.ligne)
    return fin if fin is not None and validee(fin) else None


def _lien(f: Fiche) -> str:
    if isinstance(f.ligne, Conjoint):
        return "Conjoint"
    return "Fille" if f.ligne.sexe == Agent.Sexe.FEMININ else "Fils"


DEPENDANTS = Source("dependants", "Dépendants", False, (
    *IDENTITE,
    Colonne("lien", "Lien", _lien, C, 12),
    Colonne("dependant", "Dépendant", lambda f: nom_complet(f.ligne), largeur=32),
    Colonne("date_naissance", "Date de naissance", lambda f: f.ligne.date_naissance, D, 14),
    Colonne("age", "Âge", lambda f: age(f.ligne.date_naissance, f.jour), N, 8),
    Colonne("lieu_naissance", "Lieu de naissance", lambda f: f.ligne.lieu_naissance),
    Colonne("a_charge", "À charge", _a_charge, C, 10),
    Colonne("date_fin", "Fin de prise en charge",
            lambda f: (fin := _fin(f)) and fin.date_fin, D, 14),
    Colonne("motif_fin", "Motif de la fin", lambda f: (fin := _fin(f)) and fin.get_motif_display(),
            C),
    Colonne("statut", "Statut de l'agent", lambda f: StatutAgent(f.statut).label, C, 20),
    *POSTE,
), _dependants)  # fmt: skip


# Career events.


@dataclass(frozen=True)
class Mouvement:
    jour: date
    genre: str
    avant: str = ""
    apres: str = ""
    reference: str = ""
    date_decision: date | None = None


def _suite(rows: list, champ: str) -> Iterator[tuple]:
    """Each validated row with the one before it."""
    rows = sorted((r for r in rows if validee(r)), key=lambda r: getattr(r, champ))
    return zip([None, *rows], rows, strict=False)


def _mouvements_de(agent: Agent) -> Iterator[Mouvement]:
    for avant, c in _suite(agent.contrats.all(), "date_debut"):
        yield Mouvement(c.date_debut, "Contrat" if avant else "Engagement",
                        avant.type_contrat.nom if avant else "", c.type_contrat.nom)  # fmt: skip
    for avant, a in _suite(agent.affectations.all(), "date_effet"):
        if avant is None:
            genre = "Première affectation"
        else:
            genre = "Mutation" if avant.unite_id != a.unite_id else "Changement de fonction"
        yield Mouvement(a.date_effet, genre, _poste(avant), _poste(a), a.reference_decision,
                        a.date_decision)  # fmt: skip
    for avant, c in _suite(agent.classements.all(), "date_effet"):
        if avant is None:
            genre = "Premier classement"
        else:
            meme = avant.echelon.grade_id == c.echelon.grade_id
            genre = "Avancement d'échelon" if meme else "Promotion en grade"
        yield Mouvement(c.date_effet, genre, _rang(avant), _rang(c), c.reference_decision,
                        c.date_decision)  # fmt: skip
    for _, s in _suite(agent.suspensions.all(), "date_debut"):
        yield Mouvement(s.date_debut, s.type_suspension.nom, "", "", s.reference_decision,
                        s.date_decision)  # fmt: skip
        reprise = getattr(s, "reprise", None)
        if reprise is not None and validee(reprise):
            yield Mouvement(reprise.date_reprise, "Reprise du service")
    sortie = getattr(agent, "sortie", None)
    if sortie is not None and validee(sortie):
        yield Mouvement(sortie.date_sortie, "Sortie", "", sortie.motif.nom,
                        sortie.reference_decision, sortie.date_decision)  # fmt: skip


def _poste(affectation) -> str:
    return f"{affectation.unite.nom}, {affectation.fonction.nom}" if affectation else ""


def _rang(classement) -> str:
    if classement is None:
        return ""
    return f"{classement.echelon.grade.nom}, échelon {classement.echelon.numero}"


def _mouvements(demande: Demande) -> list[Fiche]:
    contexte = Contexte(demande.jour)
    fiches = [
        Fiche(agent, m.jour, contexte, m)
        for agent in _agents()
        for m in _mouvements_de(agent)
        if demande.du <= m.jour <= demande.au
    ]
    return sorted(fiches, key=lambda f: f.ligne.jour)


MOUVEMENTS = Source("mouvements", "Mouvements de carrière", True, (
    Colonne("date", "Date d'effet", lambda f: f.ligne.jour, D, 14),
    Colonne("mouvement", "Mouvement", lambda f: f.ligne.genre, C, 24),
    *IDENTITE,
    Colonne("avant", "Avant", lambda f: f.ligne.avant, largeur=36),
    Colonne("apres", "Après", lambda f: f.ligne.apres, largeur=36),
    Colonne("reference", "Décision", lambda f: f.ligne.reference),
    Colonne("date_decision", "Date de la décision", lambda f: f.ligne.date_decision, D, 14),
    *POSTE,
), _mouvements)  # fmt: skip


# Absences and trainings.


def _absences(demande: Demande) -> Iterator[Fiche]:
    rows = (
        Absence.objects.filter(VALIDEE, date_annulation__isnull=True)
        .with_fin_effective()
        .filter(fin_absence__gte=demande.du, date_debut__lte=demande.au)
        .select_related("type", "operation")
        .order_by("date_debut", "pk")
    )
    return _rattacher(rows, lambda a: a.date_debut, demande)


ABSENCES = Source("absences", "Absences validées", True, (
    *IDENTITE,
    Colonne("type", "Type d'absence", lambda f: f.ligne.type.nom, C, 26),
    Colonne("debut", "Premier jour", lambda f: f.ligne.date_debut, D, 14),
    Colonne("fin", "Dernier jour", lambda f: f.ligne.fin_effective, D, 14),
    Colonne("jours", "Jours calendaires", lambda f: f.ligne.duree, N, 12),
    *POSTE,
), _absences)  # fmt: skip


def _formations(demande: Demande) -> Iterator[Fiche]:
    rows = (
        Inscription.objects.filter(VALIDEES, session__date_annulation__isnull=True)
        .filter(session__date_fin__gte=demande.du, session__date_debut__lte=demande.au)
        .select_related("session__formation", "session__organisme", "operation")
        .order_by("session__date_debut", "session", "agent__nom", "pk")
    )
    return _rattacher(rows, lambda i: i.session.date_debut, demande)


FORMATIONS = Source("formations", "Formations", True, (
    *IDENTITE,
    Colonne("formation", "Formation", lambda f: f.ligne.session.formation.intitule, C, 34),
    Colonne("organisme", "Organisme",
            lambda f: f.ligne.session.organisme and f.ligne.session.organisme.nom, C, 28),
    Colonne("debut", "Premier jour", lambda f: f.ligne.session.date_debut, D, 14),
    Colonne("fin", "Dernier jour", lambda f: f.ligne.session.date_fin, D, 14),
    Colonne("presence", "Présence", lambda f: f.ligne.get_presence_display(), C, 18),
    Colonne("heures", "Heures suivies", lambda f: f.ligne.heures, N, 10),
    Colonne("resultat", "Résultat", lambda f: f.ligne.get_resultat_display(), C, 18),
    Colonne("certificat", "Certificat", lambda f: f.ligne.certificat_intitule, largeur=28),
    *POSTE,
), _formations)  # fmt: skip

SOURCES = {s.cle: s for s in (AGENTS, DEPENDANTS, MOUVEMENTS, ABSENCES, FORMATIONS)}

EN_SERVICE = {"colonne": "statut", "operateur": "parmi", "valeur": [StatutAgent.ACTIF.label]}


def _standard(cle: str, nom: str, source: Source, colonnes: str, *filtres: dict, tri="") -> dict:
    return {
        "cle": cle, "nom": nom,
        "definition": {
            "source": source.cle, "colonnes": colonnes.split(), "filtres": list(filtres),
            "tris": [{"colonne": tri, "decroissant": False}] if tri else [],
        },
    }  # fmt: skip


# The lists that come with SyRH (D9, TRA-06).
STANDARDS = [
    _standard("personnel", "Personnel en activité", AGENTS,
              "matricule agent sexe service fonction grade echelon date_engagement", EN_SERVICE),
    _standard("contrats", "Contrats à durée déterminée", AGENTS,
              "matricule agent service fonction type_contrat fin_essai fin_contrat", EN_SERVICE,
              {"colonne": "fin_contrat", "operateur": "rempli", "valeur": None},
              tri="fin_contrat"),
    _standard("sorties", "Agents sortis", AGENTS,
              "matricule agent service fonction date_engagement date_sortie motif_sortie",
              {"colonne": "date_sortie", "operateur": "rempli", "valeur": None},
              tri="date_sortie"),
    _standard("enfants", "Enfants à charge", DEPENDANTS,
              "matricule agent dependant lien date_naissance age service",
              {"colonne": "lien", "operateur": "sauf", "valeur": ["Conjoint"]},
              {"colonne": "a_charge", "operateur": "parmi", "valeur": ["Oui"]}),
    _standard("mouvements", "Mouvements de la période", MOUVEMENTS,
              "date mouvement matricule agent avant apres reference"),
    _standard("absences", "Absences de la période", ABSENCES,
              "matricule agent service type debut fin jours"),
    _standard("formations", "Formations suivies", FORMATIONS,
              "matricule agent service formation debut fin presence heures resultat"),
]  # fmt: skip

__all__ = ["SOURCES", "STANDARDS", "Colonne", "Demande", "Nature", "Source"]
