from django.core.management.base import BaseCommand, CommandError

from apps.core.production import manques


class Command(BaseCommand):
    help = "Dit ce qui manque avant la mise en service."

    def handle(self, *args, **options):
        dits = manques()
        if dits:
            raise CommandError("\n".join(["À régler avant la mise en service :", *dits]))
        self.stdout.write(self.style.SUCCESS("SyRH est prêt pour la mise en service."))
