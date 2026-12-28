from django.core.management.base import BaseCommand, CommandError

from apps.core import sauvegarde


class Command(BaseCommand):
    help = "Restaure la dernière sauvegarde dans une base à part, puis la supprime."

    def add_arguments(self, parser):
        parser.add_argument(
            "--depuis", default="", help="Dossier d'une copie rapportée de l'autre site."
        )

    def handle(self, *args, **options):
        try:
            fait = sauvegarde.essayer(options["depuis"])
        except sauvegarde.SauvegardeEchouee as error:
            raise CommandError(f"La restauration a échoué. {error}") from error
        self.stdout.write(
            self.style.SUCCESS(
                f"{fait['fichier']} se restaure en {fait['secondes']} s : {fait['tables']} tables, "
                f"{fait['lignes']} lignes, {fait['documents']} documents."
            )
        )
