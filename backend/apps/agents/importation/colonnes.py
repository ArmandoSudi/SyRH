"""The sheets and columns of the import template (data import D1, D2, D4).

Every other sheet points to its agent by matricule, in its first column. A row
whose matricule is EXEMPLE is the template's example and is ignored (D3).
"""

from dataclasses import dataclass, field

EXEMPLE = "EXEMPLE"

TEXTE, DATE, CODE, SEXE, ENTIER = "texte", "date", "code", "sexe", "entier"


@dataclass(frozen=True)
class Colonne:
    cle: str  # the model field, or the code it resolves
    titre: str  # the header, as the screens name it
    genre: str = TEXTE
    obligatoire: bool = False
    exemple: object = ""
    largeur: int = 18


@dataclass(frozen=True)
class Feuille:
    nom: str
    colonnes: list[Colonne] = field(default_factory=list)

    @property
    def titres(self) -> list[str]:
        return [c.titre for c in self.colonnes]


def _matricule(titre="Matricule"):
    return Colonne("matricule", titre, CODE, True, EXEMPLE, 16)


AGENTS = Feuille("Agents", [
    _matricule(),
    Colonne("nom", "Nom", obligatoire=True, exemple="Kabila"),
    Colonne("postnom", "Postnom", exemple="Mwamba"),
    Colonne("prenom", "Prénom", exemple="Joseph"),
    Colonne("sexe", "Sexe", SEXE, True, "M", 8),
    Colonne("date_naissance", "Date de naissance", DATE, True, "14/06/1985", 16),
    Colonne("lieu_naissance", "Lieu de naissance", obligatoire=True, exemple="Kinshasa"),
    Colonne("nationalite", "Nationalité", exemple="Congolaise"),
    Colonne("adresse", "Adresse", exemple="Avenue de la Justice 12", largeur=26),
    Colonne("commune", "Commune", exemple="Gombe"),
    Colonne("ville", "Ville", exemple="Kinshasa"),
    Colonne("telephone", "Téléphone", exemple="+243 81 000 0000"),
    Colonne("telephone_secondaire", "Second téléphone"),
    Colonne("courriel", "Courriel", exemple="j.kabila@exemple.cd", largeur=26),
    Colonne("urgence_nom", "Personne à contacter", largeur=24),
    Colonne("urgence_lien", "Lien avec l'agent"),
    Colonne("urgence_telephone", "Téléphone de la personne à contacter", largeur=24),
])  # fmt: skip

CONTRATS = Feuille("Contrats", [
    _matricule(),
    Colonne("type_contrat", "Type de contrat (code)", CODE, True, "CDI"),
    Colonne("date_debut", "Date de début", DATE, True, "01/03/2015", 16),
    Colonne("date_fin", "Date de fin", DATE, largeur=16),
    Colonne("fin_periode_essai", "Fin de la période d'essai", DATE, largeur=20),
])  # fmt: skip

AFFECTATIONS = Feuille("Affectations", [
    _matricule(),
    Colonne("date_effet", "Date d'effet", DATE, True, "01/03/2015", 16),
    Colonne("unite", "Unité (code)", CODE, True, "DRH-CAR"),
    Colonne("fonction", "Fonction (code)", CODE, True, "ATB"),
])  # fmt: skip

CLASSEMENTS = Feuille("Classements", [
    _matricule(),
    Colonne("date_effet", "Date d'effet", DATE, True, "01/03/2015", 16),
    Colonne("grade", "Grade (code)", CODE, True, "AT2"),
    Colonne("echelon", "Échelon", ENTIER, True, 1, 10),
])  # fmt: skip

EPOUSES = Feuille("Épouses", [
    _matricule("Matricule de l'agent"),
    Colonne("nom", "Nom", obligatoire=True, exemple="Mbuyi"),
    Colonne("postnom", "Postnom", exemple="Tshiela"),
    Colonne("prenom", "Prénom", exemple="Marie"),
    Colonne("date_naissance", "Date de naissance", DATE, True, "12/03/1988", 16),
    Colonne("lieu_naissance", "Lieu de naissance", obligatoire=True, exemple="Kananga"),
    Colonne("date_mariage", "Date du mariage", DATE, True, "21/07/2012", 16),
])  # fmt: skip

ENFANTS = Feuille("Enfants", [
    _matricule("Matricule de l'agent"),
    Colonne("nom", "Nom", obligatoire=True, exemple="Kabila"),
    Colonne("postnom", "Postnom", exemple="Mbuyi"),
    Colonne("prenom", "Prénom", exemple="Sarah"),
    Colonne("sexe", "Sexe", SEXE, True, "F", 8),
    Colonne("date_naissance", "Date de naissance", DATE, True, "22/09/2014", 16),
    Colonne("lieu_naissance", "Lieu de naissance", obligatoire=True, exemple="Kinshasa"),
])  # fmt: skip

FEUILLES = [AGENTS, CONTRATS, AFFECTATIONS, CLASSEMENTS, EPOUSES, ENFANTS]
