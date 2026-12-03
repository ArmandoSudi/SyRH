"""The agents' alert kinds, registered with the alert engine (alert engine D8, D16)."""

from apps.alertes.registre import Contexte, Echeance, enregistrer

from .dependants import enfants_atteignant, limite_au
from .models import Agent

ENFANT_LIMITE_AGE = "ENFANT_LIMITE_AGE"
SANS_LIMITE = (
    "Le paramètre « Âge limite des enfants à charge » n'a pas de valeur au {jour} : aucune "
    "alerte d'enfant n'a été calculée."
)


def libelle_enfant(enfant) -> str:
    noms = " ".join(p.strip() for p in (enfant.prenom, enfant.nom, enfant.postnom) if p.strip())
    return f"Enfant : {noms}, né(e) le {enfant.date_naissance:%d/%m/%Y}"


@enregistrer(
    ENFANT_LIMITE_AGE,
    libelle=libelle_enfant,
    groupes=(
        "Administration du personnel",
        "Chef de service — Administration du personnel",
        "Direction RH",
    ),
)
def enfants_limite_age(contexte: Contexte):
    """A child reaching the age limit (ADM-16): the object is the child, the agent its
    parent, the due date the day it reaches the limit. An exited parent's children have no
    alert; without the parameter, nothing, with a warning."""
    limite = limite_au(contexte.jour)
    if limite is None:
        contexte.avertir(SANS_LIMITE.format(jour=f"{contexte.jour:%d/%m/%Y}"))
        return []
    sortis = set(Agent.objects.sortis(contexte.jour).values_list("pk", flat=True))
    return [
        Echeance(enfant.agent_id, enfant, jour_limite)
        for enfant, jour_limite in enfants_atteignant(contexte.jour, contexte.fin, limite)
        if enfant.agent_id not in sortis
    ]
