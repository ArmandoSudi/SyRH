from django.core.management.base import BaseCommand, CommandError

from apps.accounts import securite
from apps.accounts.models import User


class Command(BaseCommand):
    help = (
        "Réinitialise la double authentification d'un compte, dont le téléphone est perdu, et le "
        "déverrouille : elle sera configurée à la prochaine connexion."
    )

    def add_arguments(self, parser):
        parser.add_argument("identifiant")

    def handle(self, *args, identifiant, **options):
        user = User.objects.filter(username=identifiant).first()
        if user is None:
            raise CommandError(f"Aucun compte « {identifiant} ».")
        securite.reinitialiser(user)
        securite.reussir(identifiant)
        self.stdout.write(self.style.SUCCESS(f"Double authentification réinitialisée : {user}."))
