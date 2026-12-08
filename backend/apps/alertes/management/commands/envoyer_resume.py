"""Send a run's daily digests again (notifications D11): those already sent are skipped."""

from django.core.management.base import BaseCommand, CommandError

from apps.alertes import resume
from apps.alertes.models import EtatExecution, ExecutionAlertes


class Command(BaseCommand):
    help = (
        "Envoie les résumés quotidiens d'un calcul des alertes (le dernier réussi par défaut) "
        "aux destinataires qui ne les ont pas encore reçus."
    )

    def add_arguments(self, parser):
        parser.add_argument("--execution", type=int, help="Numéro du calcul.")

    def handle(self, *args, execution=None, **options):
        runs = ExecutionAlertes.objects.filter(etat=EtatExecution.REUSSIE)
        run = runs.filter(pk=execution).first() if execution else runs.first()
        if run is None:
            raise CommandError(
                f"Aucun calcul réussi n° {execution}." if execution else "Aucun calcul réussi."
            )
        bilan = resume.envoyer(run)
        self.stdout.write(
            f"{run} — {bilan['resumes_envoyes']} résumé(s) envoyé(s), "
            f"{bilan['erreurs_envoi']} erreur(s)."
        )
        for message in run.erreurs_envoi:
            self.stdout.write(self.style.WARNING(message))
