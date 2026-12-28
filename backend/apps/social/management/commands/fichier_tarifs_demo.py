from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.social.models import Prestataire
from apps.social.tarifs_exemple import HOPITAL_3, fichier


class Command(BaseCommand):
    help = (
        "Écrit un fichier Excel de tarifs fictifs, à importer dans « Social › Tarifs » pour "
        "l'Hôpital du Fleuve. Développement uniquement : refuse de s'exécuter quand DEBUG est "
        "désactivé."
    )

    def add_arguments(self, parser):
        parser.add_argument("chemin", type=Path, help="le fichier .xlsx à écrire")
        parser.add_argument("--erreurs", action="store_true", help="avec des erreurs à corriger")

    def handle(self, *args, chemin: Path, erreurs: bool, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Fichier de démonstration refusé : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        prestataire = Prestataire.objects.filter(code="HDF").first()
        if prestataire is None:
            raise CommandError("Lancez d'abord create_demo_tarifs.")
        if chemin.exists():
            raise CommandError(f"{chemin} existe déjà : choisissez un autre nom.")
        chemin.write_bytes(fichier(prestataire, HOPITAL_3, erreurs=erreurs))
        self.stdout.write(self.style.SUCCESS(f"Fichier écrit : {chemin}"))
