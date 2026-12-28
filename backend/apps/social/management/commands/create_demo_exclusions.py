"""Demo exclusions from medical cover: one approved, one waiting for the chef (exclusions D1 to D3).
Needs create_demo_agents. Refuses to run when DEBUG is off; does nothing once exclusions exist."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents.models import Agent
from apps.social import exclusions
from apps.social.models import Exclusion
from apps.validations import services

# days from today of the first day, number in the matricule, whole family, reason, whether approved
EXCLUSIONS = [
    (-2, "0015", False, "Bons utilisés par une autre personne", True),
    (1, "0007", True, "Fausses déclarations sur la composition de la famille", False),
]


class Command(BaseCommand):
    help = (
        "Charge des exclusions de soins fictives, pour la démonstration. Demande create_demo_users "
        "et create_demo_agents. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Exclusions de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_bons", stdout=self.stdout)
        creees = 0
        compte = get_user_model().objects.get
        with transaction.atomic():
            if not Exclusion.objects.exists():
                for jours, numero, famille, motif, approuvee in EXCLUSIONS:
                    agent = Agent.objects.filter(matricule__contains=f"/{numero}/").first()
                    if agent is None:
                        continue
                    debut = timezone.localdate() + timedelta(days=jours)
                    e = exclusions.saisir(
                        compte(username="demo.social"), agent, None, famille, debut, None, motif
                    )
                    if approuvee:
                        services.valider(e.operation, compte(username="demo.chef-social"))
                        services.valider(e.operation, compte(username="demo.direction"))
                    creees += 1
        self.stdout.write(self.style.SUCCESS(f"Exclusions de démonstration : {creees} créées."))
