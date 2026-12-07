"""Demo sick and maternity leave (maternity and sickness, group 6), one agent per case:

- a maternity leave with its birth date, ending within 15 days;
- a sick leave in progress, close to six months of cumul;
- a sick leave past six months, validated by the superior and awaiting the Direction RH;
- three separate sick leaves within 12 months.

Entered by demo.personnel and validated by demo.chef-personnel, dates relative to today. Runs
once: nothing is added when one of these absences exists.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import transaction
from django.utils import timezone

from apps.agents import absences
from apps.agents.models import Absence

from .create_demo_absences import AUTEUR, VALIDEUR
from .create_demo_absences import Command as AbsencesCommand

MATERNITE = "Congé de maternité"
# matricule, type code, first and last day (days from today), reason. SyRH sets the last day of
# the maternity leave.
MALADIES_DEMO = [
    ("ARPTC/0015/2017", "MAT", -80, -80, MATERNITE),
    ("ARPTC/0005/2012", "MAL", -232, -98, "Arrêt de longue durée"),
    ("ARPTC/0005/2012", "MAL", -20, 15, "Nouvel arrêt, certificat du mois"),
    ("ARPTC/0007/2015", "MAL", -250, -90, "Arrêt de plusieurs mois"),
    ("ARPTC/0007/2015", "MAL", 3, 40, "Prolongation de l'arrêt"),
    ("ARPTC/0004/2011", "MAL", -200, -198, "Arrêt de trois jours"),
    ("ARPTC/0004/2011", "MAL", -120, -117, "Arrêt de quatre jours"),
    ("ARPTC/0004/2011", "MAL", -25, -22, "Nouvel arrêt de quatre jours"),
]
NAISSANCE = -45


class Command(AbsencesCommand):
    help = (
        "Charge des congés de maladie et de maternité fictifs pour la démonstration, dont un "
        "au-delà de six mois de cumul. Exécute d'abord create_demo_absences ; les comptes "
        "demo.personnel et demo.chef-personnel doivent exister (create_demo_users). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Congés de maladie de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_absences", stdout=self.stdout)
        User = get_user_model()
        auteur = User.objects.get(username=AUTEUR)
        valideur = User.objects.get(username=VALIDEUR)
        created = 0
        if not Absence.objects.filter(motif__in=[m[-1] for m in MALADIES_DEMO]).exists():
            with transaction.atomic():
                for entree in MALADIES_DEMO:
                    created += self.absence(auteur, valideur, *entree, ("validee",))
                absences.enregistrer_naissance(
                    Absence.objects.get(motif=MATERNITE),
                    timezone.localdate() + timedelta(days=NAISSANCE),
                    auteur,
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"Congés de maladie et de maternité de démonstration prêts : {created} créés."
            )
        )
