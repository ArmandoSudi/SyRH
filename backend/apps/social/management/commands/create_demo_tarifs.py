from datetime import date

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.social import tarifs
from apps.social.models import OrigineGrille, Prestataire
from apps.social.tarifs_exemple import HOPITAL, HOPITAL_2, PHARMACIE


class Command(BaseCommand):
    help = (
        "Charge des grilles tarifaires fictives, pour la démonstration. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Tarifs de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_prestataires", stdout=self.stdout)
        annee = timezone.localdate().year
        creees = 0
        for code, versions in (
            ("HDF", ((date(annee - 1, 1, 1), HOPITAL), (date(annee, 1, 1), HOPITAL_2))),
            ("PHP", ((date(annee, 1, 1), PHARMACIE),)),
        ):
            prestataire = Prestataire.objects.get(code=code)
            if prestataire.grilles.exists():
                continue
            with transaction.atomic():
                for jour, lignes in versions:
                    grille = tarifs.creer(prestataire, jour, OrigineGrille.VIDE, None, lignes)
                    creees += 1
                    self.stdout.write(f"créée  {grille}")
        fait = f"Tarifs de démonstration prêts : {creees} versions créées."
        self.stdout.write(self.style.SUCCESS(fait))
