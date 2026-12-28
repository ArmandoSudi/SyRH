from django.core.management.base import BaseCommand, CommandError

from apps.core import sauvegarde


class Command(BaseCommand):
    help = "Sauvegarde la base et les documents, puis les copie hors site."

    def handle(self, *args, **options):
        try:
            faite = sauvegarde.sauvegarder()
        except sauvegarde.SauvegardeEchouee as error:
            raise CommandError(f"Sauvegarde échouée. {error}") from error
        self.stdout.write(self.style.SUCCESS(f"Sauvegarde faite : {faite['fichier']}."))
        if not faite["copie"]["ok"]:
            self.stderr.write(f"Pas de copie hors site. {faite['copie']['erreur']}")
