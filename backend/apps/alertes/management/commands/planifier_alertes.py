"""Queue today's alert computation for the worker (alert engine D2).

Run every day by the systemd timer syrh-alertes.timer; the db_worker executes the task."""

from django.core.management.base import BaseCommand

from apps.alertes.tasks import calculer_alertes


class Command(BaseCommand):
    help = "Met en file le calcul des alertes du jour, exécuté par le db_worker."

    def add_arguments(self, parser):
        parser.add_argument("--jour", help="Jour à calculer, AAAA-MM-JJ (par défaut aujourd'hui).")

    def handle(self, *args, jour=None, **options):
        result = calculer_alertes.enqueue(jour)
        self.stdout.write(f"Calcul des alertes mis en file : tâche {result.id}.")
