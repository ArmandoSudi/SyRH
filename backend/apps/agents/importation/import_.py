"""Running a filled template through the models' rules (data import D5 to D9).

importer() saves every row inside one transaction, in the order of D6, each row
through its model's full_clean() and save(). A dry run (verifier=True), or a run
with any error, rolls everything back: nothing is half imported.
"""

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.referentiels.models import (
    Echelon,
    Fonction,
    TypeContrat,
    UniteOrganisationnelle,
    fr,
)

from ..models import (
    Affectation,
    Agent,
    Classement,
    Conjoint,
    Contrat,
    Coordonnees,
    Enfant,
    ImportDossiers,
)
from .colonnes import AFFECTATIONS, AGENTS, CLASSEMENTS, CONTRATS, ENFANTS, EPOUSES, Feuille
from .lecture import FichierInvalide, Ligne, lire

IDENTITE = ("matricule", "nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance")
COORDONNEES = ("adresse", "commune", "ville", "telephone", "telephone_secondaire", "courriel",
               "urgence_nom", "urgence_lien", "urgence_telephone")  # fmt: skip

DOUBLON = "Matricule en double dans le fichier (déjà à la ligne {ligne})."
AGENT_ABSENT = "Aucun agent de ce matricule dans la feuille « Agents »."
AGENT_REFUSE = "Non vérifiée : l'agent {matricule} est refusé (feuille « Agents », ligne {ligne})."
CODE_INCONNU = "Code inconnu : « {code} »."
CODE_FERME = "Le code « {code} » n'est pas ouvert le {jour}."
DEJA_IMPORTE = "Ce fichier a déjà été importé le {jour} par {auteur}."
ECHELON_INCONNU = "Le grade « {grade} » n'a pas d'échelon {numero} ouvert le {jour}."

COMPTES = ("agents", "coordonnees", "contrats", "affectations", "classements", "conjoints",
           "enfants")  # fmt: skip


@dataclass
class Erreur:
    feuille: str
    ligne: int
    colonne: str  # the column title, empty for the whole row
    message: str

    def as_dict(self) -> dict:
        return {"feuille": self.feuille, "ligne": self.ligne, "colonne": self.colonne,
                "message": self.message}  # fmt: skip


@dataclass
class Resultat:
    comptes: dict[str, int] = field(default_factory=lambda: dict.fromkeys(COMPTES, 0))
    erreurs: list[Erreur] = field(default_factory=list)
    enregistre: bool = False

    @property
    def valide(self) -> bool:
        return not self.erreurs

    def as_dict(self) -> dict:
        return {"comptes": self.comptes, "erreurs": [e.as_dict() for e in self.erreurs],
                "enregistre": self.enregistre}  # fmt: skip


class _Annule(Exception):
    """Leaves the transaction to roll it back."""


def _ouvert(row, jour: date) -> bool:
    return row.date_ouverture <= jour and (row.date_fermeture is None or jour < row.date_fermeture)


class _Codes:
    """The reference rows by code, loaded once; the one open on a day is picked here."""

    def __init__(self):
        self.par_modele = {}
        for nom, queryset in (
            ("type_contrat", TypeContrat.objects.all()),
            ("unite", UniteOrganisationnelle.objects.all()),
            ("fonction", Fonction.objects.all()),
        ):
            rows = defaultdict(list)
            for row in queryset:
                rows[row.code.upper()].append(row)
            self.par_modele[nom] = rows
        self.echelons = defaultdict(list)
        for row in Echelon.objects.select_related("grade"):
            self.echelons[row.grade.code.upper()].append(row)

    def ouvert(self, nom: str, code: str, jour: date):
        rows = self.par_modele[nom].get(code)
        if not rows:
            raise ValueError(CODE_INCONNU.format(code=code))
        row = next((r for r in rows if _ouvert(r, jour)), None)
        if row is None:
            raise ValueError(CODE_FERME.format(code=code, jour=fr(jour)))
        return row

    def echelon(self, grade: str, numero: int, jour: date) -> Echelon:
        rows = self.echelons.get(grade)
        if not rows:
            raise ValueError(CODE_INCONNU.format(code=grade))
        row = next((r for r in rows if r.numero == numero and _ouvert(r, jour)), None)
        if row is None:
            raise ValueError(ECHELON_INCONNU.format(grade=grade, numero=numero, jour=fr(jour)))
        return row


class _Import:
    def __init__(self, feuilles: dict[str, list[Ligne]], auteur, resultat: Resultat):
        self.feuilles = feuilles
        self.auteurs = {"cree_par": auteur, "modifie_par": auteur}
        self.resultat = resultat
        self.codes = _Codes()
        self.agents: dict[str, Agent] = {}  # matricule -> saved agent
        self.refuses: dict[str, int] = {}  # matricule -> its row in Agents

    def erreur(self, ligne: Ligne, colonne: str, message: str) -> None:
        self.resultat.erreurs.append(Erreur(ligne.feuille, ligne.numero, colonne, message))

    def erreurs_de(self, ligne: Ligne, feuille: Feuille, error: ValidationError) -> None:
        """A model's errors on the columns of its fields; the others on the row."""
        titres = {c.cle: c.titre for c in feuille.colonnes}
        titres["agent"] = feuille.colonnes[0].titre  # the matricule column
        if not hasattr(error, "error_dict"):
            for message in error.messages:
                self.erreur(ligne, "", message)
            return
        for nom, messages in error.message_dict.items():
            for message in messages:
                self.erreur(ligne, titres.get(nom, ""), message)

    def enregistrer(self, ligne: Ligne, feuille: Feuille, row, compte: str) -> bool:
        """full_clean() then save, in a savepoint so a refused row leaves no trace."""
        try:
            with transaction.atomic():
                # The authors are the importing user, known to exist: not looked up per row.
                row.full_clean(exclude=["cree_par", "modifie_par"])
                row.save()
        except ValidationError as error:
            self.erreurs_de(ligne, feuille, error)
            return False
        except IntegrityError as error:
            self.erreur(ligne, "", f"Refusée par la base de données : {error}")
            return False
        self.resultat.comptes[compte] += 1
        return True

    def lisible(self, ligne: Ligne) -> bool:
        for titre, message in ligne.erreurs.items():
            self.erreur(ligne, titre, message)
        return not ligne.erreurs

    # --- Agents and their contact details -------------------------------------------
    def agents_(self) -> None:
        vus: dict[str, int] = {}
        for ligne in self.feuilles[AGENTS.nom]:
            matricule = ligne.valeurs.get("matricule") or ""
            if matricule in vus:
                self.erreur(ligne, "Matricule", DOUBLON.format(ligne=vus[matricule]))
                continue
            if matricule:
                vus[matricule] = ligne.numero
            if not self.lisible(ligne):
                self.refuses[matricule] = ligne.numero
                continue
            v = ligne.valeurs
            agent = Agent(**{name: v[name] for name in IDENTITE}, **self.auteurs)
            if v.get("nationalite"):
                agent.nationalite = v["nationalite"]
            if not self.enregistrer(ligne, AGENTS, agent, "agents"):
                self.refuses[matricule] = ligne.numero
                continue
            self.agents[agent.matricule] = agent
            contact = {name: v.get(name) or "" for name in COORDONNEES}
            if any(contact.values()):
                coordonnees = Coordonnees(agent=agent, **contact, **self.auteurs)
                self.enregistrer(ligne, AGENTS, coordonnees, "coordonnees")

    def agent_de(self, ligne: Ligne) -> Agent | None:
        """The row's agent, saved by this import, or None with the reason reported."""
        matricule = ligne.valeurs.get("matricule") or ""
        if not matricule:
            self.lisible(ligne)
            return None
        if matricule in self.refuses:
            self.erreur(ligne, "", AGENT_REFUSE.format(matricule=matricule,
                                                       ligne=self.refuses[matricule]))  # fmt: skip
            return None
        agent = self.agents.get(matricule)
        if agent is None:
            self.erreur(ligne, feuille_de(ligne).colonnes[0].titre, AGENT_ABSENT)
            return None
        return agent if self.lisible(ligne) else None

    def lignes(self, feuille: Feuille, date_cle: str) -> list[Ligne]:
        """A sheet's rows by agent then date, so each agent's history goes in order."""
        return sorted(
            self.feuilles[feuille.nom],
            key=lambda row: (str(row.valeurs.get("matricule") or ""),
                             row.valeurs.get(date_cle) or date.min, row.numero),
        )  # fmt: skip

    def code(self, ligne: Ligne, feuille: Feuille, nom: str, jour: date):
        try:
            return self.codes.ouvert(nom, ligne.valeurs[nom], jour)
        except ValueError as error:
            titre = next(c.titre for c in feuille.colonnes if c.cle == nom)
            self.erreur(ligne, titre, str(error))
            return None

    # --- Career history ---------------------------------------------------------------
    def contrats(self) -> None:
        for ligne in self.lignes(CONTRATS, "date_debut"):
            agent = self.agent_de(ligne)
            if agent is None:
                continue
            v = ligne.valeurs
            type_contrat = self.code(ligne, CONTRATS, "type_contrat", v["date_debut"])
            if type_contrat is None:
                continue
            row = Contrat(agent=agent, type_contrat=type_contrat, date_debut=v["date_debut"],
                          date_fin=v["date_fin"], fin_periode_essai=v["fin_periode_essai"],
                          **self.auteurs)  # fmt: skip
            self.enregistrer(ligne, CONTRATS, row, "contrats")

    def affectations(self) -> None:
        for ligne in self.lignes(AFFECTATIONS, "date_effet"):
            agent = self.agent_de(ligne)
            if agent is None:
                continue
            jour = ligne.valeurs["date_effet"]
            unite = self.code(ligne, AFFECTATIONS, "unite", jour)
            fonction = self.code(ligne, AFFECTATIONS, "fonction", jour)
            if unite is None or fonction is None:
                continue
            row = Affectation(agent=agent, unite=unite, fonction=fonction, date_effet=jour,
                              **self.auteurs)  # fmt: skip
            self.enregistrer(ligne, AFFECTATIONS, row, "affectations")

    def classements(self) -> None:
        for ligne in self.lignes(CLASSEMENTS, "date_effet"):
            agent = self.agent_de(ligne)
            if agent is None:
                continue
            v = ligne.valeurs
            try:
                echelon = self.codes.echelon(v["grade"], v["echelon"], v["date_effet"])
            except ValueError as error:
                self.erreur(ligne, "Grade (code)", str(error))
                continue
            row = Classement(agent=agent, echelon=echelon, date_effet=v["date_effet"],
                             **self.auteurs)  # fmt: skip
            self.enregistrer(ligne, CLASSEMENTS, row, "classements")

    # --- Dependants ---------------------------------------------------------------------
    def epouses(self) -> None:
        for ligne in self.lignes(EPOUSES, "date_mariage"):
            agent = self.agent_de(ligne)
            if agent is None:
                continue
            v = ligne.valeurs
            row = Conjoint(agent=agent, nom=v["nom"], postnom=v["postnom"], prenom=v["prenom"],
                           date_naissance=v["date_naissance"],
                           lieu_naissance=v["lieu_naissance"], date_mariage=v["date_mariage"],
                           **self.auteurs)  # fmt: skip
            self.enregistrer(ligne, EPOUSES, row, "conjoints")

    def enfants(self) -> None:
        for ligne in self.lignes(ENFANTS, "date_naissance"):
            agent = self.agent_de(ligne)
            if agent is None:
                continue
            v = ligne.valeurs
            row = Enfant(agent=agent, nom=v["nom"], postnom=v["postnom"], prenom=v["prenom"],
                         sexe=v["sexe"], date_naissance=v["date_naissance"],
                         lieu_naissance=v["lieu_naissance"], **self.auteurs)  # fmt: skip
            self.enregistrer(ligne, ENFANTS, row, "enfants")

    def executer(self) -> None:
        self.agents_()
        self.contrats()
        self.affectations()
        self.classements()
        self.epouses()
        self.enfants()


def feuille_de(ligne: Ligne) -> Feuille:
    return next(f for f in (AGENTS, CONTRATS, AFFECTATIONS, CLASSEMENTS, EPOUSES, ENFANTS)
                if f.nom == ligne.feuille)  # fmt: skip


def _trier(erreurs: list[Erreur]) -> list[Erreur]:
    ordre = {nom: i for i, nom in enumerate(
        (AGENTS.nom, CONTRATS.nom, AFFECTATIONS.nom, CLASSEMENTS.nom, EPOUSES.nom, ENFANTS.nom)
    )}  # fmt: skip
    return sorted(erreurs, key=lambda e: (ordre.get(e.feuille, 99), e.ligne))


def empreinte(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest()


def importer(contenu: bytes, auteur, *, verifier: bool = True, nom_fichier: str = "") -> Resultat:
    """Check (verifier=True) or import a filled template (D7, D8, D14). Raises
    FichierInvalide when the file is not the template or was imported already."""
    signature = empreinte(contenu)
    deja = ImportDossiers.objects.select_related("cree_par").filter(empreinte=signature).first()
    if deja is not None:
        qui = deja.cree_par.get_full_name() or deja.cree_par.username if deja.cree_par else "?"
        raise FichierInvalide(DEJA_IMPORTE.format(jour=fr(deja.date_creation.date()), auteur=qui))
    feuilles = lire(contenu)
    resultat = Resultat()
    try:
        with transaction.atomic():
            _Import(feuilles, auteur, resultat).executer()
            if verifier or resultat.erreurs:
                raise _Annule
            ImportDossiers.objects.create(
                nom_fichier=nom_fichier[:255] or "import.xlsx", empreinte=signature,
                comptes=resultat.comptes, cree_par=auteur, modifie_par=auteur,
            )  # fmt: skip
            resultat.enregistre = True
    except _Annule:
        pass
    resultat.erreurs = _trier(resultat.erreurs)
    return resultat
