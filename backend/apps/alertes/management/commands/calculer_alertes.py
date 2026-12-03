"""Compute the alerts now, without the worker (alert engine D2): development, demo data and
recovery of a missed day."""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.alertes import moteur


class Command(BaseCommand):
    help = "Calcule les alertes tout de suite, sans passer par le db_worker."

    def add_arguments(self, parser):
        parser.add_argument("--jour", type=date.fromisoformat, help="Jour à calculer, AAAA-MM-JJ.")

    def handle(self, *args, jour=None, **options):
        try:
            execution = moteur.calculer(jour)
        except moteur.CalculEchoue as error:
            raise CommandError(f"Le calcul des alertes a échoué : {error}") from None
        totaux = execution.totaux
        self.stdout.write(
            f"{execution} — {totaux['ouvertes']} ouverte(s), {totaux['echues']} échue(s), "
            f"{totaux['resolues']} résolue(s)."
        )
        for message in execution.avertissements:
            self.stdout.write(self.style.WARNING(message))
