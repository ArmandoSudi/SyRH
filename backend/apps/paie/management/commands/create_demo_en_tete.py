"""Demo header of the payslips (payslip plan 4.1): an address that says it is an example. Refuses to
run when DEBUG is off; does nothing once a header exists, so running it twice changes nothing.
create_demo_periodes runs it."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.paie import en_tetes
from apps.paie.models import EnTeteBulletin, PeriodePaie

ADRESSE = "Adresse d'exemple, 1\nCommune de démonstration\nKinshasa"


class Command(BaseCommand):
    help = (
        "Charge un en-tête de bulletin de démonstration. Développement uniquement : refuse de "
        "s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "En-tête de démonstration refusé : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        if EnTeteBulletin.objects.exists():
            self.stdout.write(self.style.SUCCESS("En-tête de démonstration : 0 créé."))
            return
        auteur = get_user_model().objects.filter(username="demo.remuneration").first()
        premiere = PeriodePaie.objects.order_by("mois").first()
        jour = premiere.mois if premiere else timezone.localdate().replace(day=1)
        en_tetes.enregistrer({"date_effet": jour, "adresse": ADRESSE}, auteur)
        self.stdout.write(self.style.SUCCESS("En-tête de démonstration : 1 créé."))
