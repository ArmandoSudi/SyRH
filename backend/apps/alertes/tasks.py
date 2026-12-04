"""Background tasks of the alert engine (D1, D2), run by the db_worker."""

from datetime import date

from django.tasks import task

from . import moteur, resume


@task
def calculer_alertes(jour: str | None = None) -> dict:
    """Compute the alerts for `jour` (ISO date, default today). A failed run is recorded in
    the journal, then raised so the worker marks the task failed too. After a successful run,
    the daily digests go out (notifications D8), the run's alerts already saved."""
    execution = moteur.calculer(date.fromisoformat(jour) if jour else None)
    envoi = resume.envoyer(execution)
    return {"execution": execution.pk, "etat": execution.etat, **execution.totaux, **envoi}
