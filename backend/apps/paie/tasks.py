"""Background tasks of the pay, run by the db_worker."""

from django.tasks import task

from . import envois


@task
def envoyer_bulletins(lot: int) -> dict:
    """Email the payslips a sending has left to send (payslips by email D9)."""
    return envois.executer(lot)
