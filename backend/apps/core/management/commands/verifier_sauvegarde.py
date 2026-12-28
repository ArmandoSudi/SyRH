from django.core.management.base import BaseCommand, CommandError

from apps.core import sauvegarde


class Command(BaseCommand):
    help = "Écrit à l'administrateur du système si une sauvegarde manque."

    def handle(self, *args, **options):
        dits = sauvegarde.prevenir()
        if dits:
            raise CommandError("\n".join(dits))
        self.stdout.write(self.style.SUCCESS("Les sauvegardes sont en ordre."))
