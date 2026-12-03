"""Background tasks of the alert engine (D1, D2), run by the db_worker."""

from datetime import date

from django.tasks import task

from . import moteur


@task
def calculer_alertes(jour: str | None = None) -> dict:
    """Compute the alerts for `jour` (ISO date, default today). A failed run is recorded in
    the journal, then raised so the worker marks the task failed too."""
    execution = moteur.calculer(date.fromisoformat(jour) if jour else None)
    return {"execution": execution.pk, "etat": execution.etat, **execution.totaux}
