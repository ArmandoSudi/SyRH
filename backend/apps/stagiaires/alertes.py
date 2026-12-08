"""The end of an internship, for the alert engine (interns D12)."""

from datetime import date

from apps.alertes.registre import Contexte, Echeance, enregistrer
from apps.referentiels.models import fr

from .models import Stage

FIN_STAGE = "FIN_STAGE"


def stages():
    return Stage.objects.select_related("type", "unite")


def libelle_stage(stage: Stage, echeance: date | None = None) -> str:
    return f"{stage.type.nom} depuis le {fr(stage.date_debut)}, {stage.unite.nom}"


@enregistrer(
    FIN_STAGE,
    libelle=libelle_stage,
    groupes=(
        "Administration du personnel",
        "Chef de service — Administration du personnel",
        "Direction RH",
    ),
    objets=stages,
)
def fins_de_stage(contexte: Contexte):
    """The actual last day of the validated internships: an extension moves it, a cancellation
    removes it."""
    rows = (
        Stage.objects.valides()
        .complets(contexte.jour)
        .filter(fin__range=(contexte.jour, contexte.fin))
    )
    return [Echeance(None, s, s.fin, stagiaire_id=s.stagiaire_id) for s in rows]
