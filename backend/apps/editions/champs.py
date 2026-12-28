"""The fields a template may hold (D2, D3): what each says, and its value for an agent.

Adding one gives every editor of templates a new piece of the agent's record: no pay, no sanction,
no care, no contact detail.
"""

import re
from collections.abc import Callable
from datetime import date, timedelta
from functools import cached_property

from django.utils import timezone

from apps.agents.durees import anciennete_au
from apps.agents.releves import MOIS

CHAMP = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
MANQUE = "[à compléter : {libelle}]"
MANQUANT = re.compile(r"\[à compléter\b[^\]]*\]")
INCONNU = "Le champ « {nom} » n'existe pas."
ACCOLADES = "Des accolades ne sont pas fermées, ou entourent autre chose qu'un champ."


def en_lettres(jour: date | None) -> str:
    """« 1er mars 2026 »."""
    if jour is None:
        return ""
    return f"{'1er' if jour.day == 1 else jour.day} {MOIS[jour.month - 1]} {jour.year}"


class Dossier:
    """What the fields read of an agent, on the day the document is issued, or on the last day in
    service of who has left (D9). Validated data only."""

    def __init__(self, agent, aujourdhui: date | None = None):
        self.agent = agent
        self.aujourdhui = aujourdhui or timezone.localdate()

    @cached_property
    def sortie(self):
        return self.agent.sortie_au(self.aujourdhui)

    @cached_property
    def jour(self) -> date:
        return self.sortie.date_sortie if self.sortie else self.aujourdhui

    @cached_property
    def affectation(self):
        return self.agent.affectation_au(self.jour)

    @cached_property
    def classement(self):
        return self.agent.classement_au(self.jour)

    @cached_property
    def contrat(self):
        return self.agent.contrat_au(self.jour)

    @cached_property
    def ancienne_affectation(self):
        row = self.affectation
        return row and self.agent.affectation_au(row.date_effet - timedelta(days=1))

    @cached_property
    def ancien_classement(self):
        row = self.classement
        return row and self.agent.classement_au(row.date_effet - timedelta(days=1))

    @property
    def feminin(self) -> bool:
        return self.agent.sexe == "F"

    def anciennete(self) -> str:
        lue = anciennete_au(self.agent, self.aujourdhui)
        if lue is None:
            return ""
        morceaux = []
        if lue.annees:
            morceaux.append(f"{lue.annees} an{'s' if lue.annees > 1 else ''}")
        if lue.mois:
            morceaux.append(f"{lue.mois} mois")
        return " et ".join(morceaux) or f"{lue.jours} jour{'s' if lue.jours > 1 else ''}"


def _nom(row, chemin: str) -> str:
    for attribut in chemin.split("."):
        row = getattr(row, attribut, None)
        if row is None:
            return ""
    return str(row)


Lecture = Callable[[Dossier], str]

# Field -> what the editor reads beside it, the value of the invented agent (D5), the reading.
CHAMPS: dict[str, tuple[str, str, Lecture]] = {
    "civilite": ("Monsieur ou Madame", "Madame",
                 lambda d: "Madame" if d.feminin else "Monsieur"),
    "nom_complet": ("Nom, postnom et prénom", "Mwamba Ilunga Agnès", lambda d: " ".join(filter(
        None, (d.agent.nom, d.agent.postnom, d.agent.prenom)))),
    "matricule": ("Matricule", "ARPTC/0000/2012", lambda d: d.agent.matricule),
    "e": ("« e » pour une femme, rien pour un homme : engagé{{e}}", "e",
          lambda d: "e" if d.feminin else ""),
    "il": ("il ou elle", "elle", lambda d: "elle" if d.feminin else "il"),
    "date_naissance": ("Date de naissance", "4 mai 1985",
                       lambda d: en_lettres(d.agent.date_naissance)),
    "lieu_naissance": ("Lieu de naissance", "Kananga", lambda d: d.agent.lieu_naissance),
    "nationalite": ("Nationalité", "Congolaise", lambda d: d.agent.nationalite),
    "fonction": ("Fonction", "Juriste", lambda d: _nom(d.affectation, "fonction.nom")),
    "service": ("Service", "Service Juridique", lambda d: _nom(d.affectation, "unite.nom")),
    "grade": ("Grade", "Attaché de bureau de 1ère classe",
              lambda d: _nom(d.classement, "echelon.grade.nom")),
    "echelon": ("Échelon", "3", lambda d: _nom(d.classement, "echelon.numero")),
    "categorie": ("Catégorie", "Cadres de collaboration",
                  lambda d: _nom(d.classement, "echelon.grade.categorie.nom")),
    "type_contrat": ("Type de contrat", "Contrat à durée indéterminée",
                     lambda d: _nom(d.contrat, "type_contrat.nom")),
    "date_engagement": ("Date d'engagement", "1er février 2012",
                        lambda d: en_lettres(d.agent.date_engagement)),
    "anciennete": ("Ancienneté", "14 ans et 3 mois", Dossier.anciennete),
    "date_du_jour": ("Date du document", "28 mai 2026", lambda d: en_lettres(d.aujourdhui)),
    "date_sortie": ("Dernier jour de service", "30 avril 2026",
                    lambda d: en_lettres(d.sortie and d.sortie.date_sortie)),
    "motif_sortie": ("Motif de la sortie", "Retraite", lambda d: _nom(d.sortie, "motif.nom")),
    "date_affectation": ("Date de la dernière affectation", "2 mars 2026",
                         lambda d: en_lettres(d.affectation and d.affectation.date_effet)),
    "ancien_service": ("Service précédent", "Service Logistique",
                       lambda d: _nom(d.ancienne_affectation, "unite.nom")),
    "ancienne_fonction": ("Fonction précédente", "Assistant juridique",
                          lambda d: _nom(d.ancienne_affectation, "fonction.nom")),
    "date_classement": ("Date du dernier classement", "1er janvier 2026",
                        lambda d: en_lettres(d.classement and d.classement.date_effet)),
    "ancien_grade": ("Grade précédent", "Attaché de bureau de 2ème classe",
                     lambda d: _nom(d.ancien_classement, "echelon.grade.nom")),
    "ancien_echelon": ("Échelon précédent", "5",
                       lambda d: _nom(d.ancien_classement, "echelon.numero")),
}  # fmt: skip
# Empty for a man: nothing is missing.
FACULTATIFS = {"e"}


def verifier(texte: str) -> list[str]:
    """Why a text is not a template, or nothing."""
    inconnus = dict.fromkeys(nom for nom in CHAMP.findall(texte) if nom not in CHAMPS)
    erreurs = [INCONNU.format(nom=nom) for nom in inconnus]
    reste = CHAMP.sub("", texte)
    if "{{" in reste or "}}" in reste:
        erreurs.append(ACCOLADES)
    return erreurs


def _remplacer(texte: str, lire: Callable[[str], str]) -> str:
    def valeur(trouve: re.Match) -> str:
        nom = trouve[1]
        lue = lire(nom)
        if not lue and nom not in FACULTATIFS:
            return MANQUE.format(libelle=CHAMPS[nom][0].lower())
        return lue

    return CHAMP.sub(valeur, texte)


def remplir(texte: str, dossier: Dossier) -> str:
    """The text for this agent; what the record lacks is said in its place (D8)."""
    return _remplacer(texte, lambda nom: CHAMPS[nom][2](dossier))


def exemple(texte: str) -> str:
    return _remplacer(texte, lambda nom: CHAMPS[nom][1])
