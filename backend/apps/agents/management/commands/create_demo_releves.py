"""Demo absence statement (days of absence for pay, group 5):

- last month submitted by demo.personnel and validated by demo.chef-personnel, with two
  unjustified absences;
- afterwards one of them cancelled and another recorded late, so this month shows corrections;
- this month, one unjustified absence validated and one awaiting validation.

Runs once: nothing is added when a statement exists.
"""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import transaction
from django.utils import timezone

from apps.agents import absences, releves
from apps.agents.models import Absence, ReleveAbsences
from apps.validations import services

from .create_demo_absences import AUTEUR, VALIDEUR
from .create_demo_absences import Command as AbsencesCommand

ANNULEE = "Absent du poste, sans nouvelles"


def jour(mois: date, semaine: int, rang: int) -> int:
    """Days from today to a weekday (0 for Monday) of the month's nth full week."""
    lundi = mois + timedelta(days=-mois.weekday() % 7 + 7 * (semaine - 1))
    return (lundi + timedelta(days=rang) - timezone.localdate()).days


class Command(AbsencesCommand):
    help = (
        "Charge un relevé des absences fictif pour la démonstration : le mois dernier validé, "
        "ce mois-ci avec des corrections. Exécute d'abord create_demo_absences ; les comptes "
        "demo.personnel et demo.chef-personnel doivent exister (create_demo_users). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Relevé des absences de démonstration refusé : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_absences", stdout=self.stdout)
        User = get_user_model()
        auteur = User.objects.get(username=AUTEUR)
        valideur = User.objects.get(username=VALIDEUR)
        created = 0
        if not ReleveAbsences.objects.exists():
            with transaction.atomic():
                self.charger(auteur, valideur)
            created = 1
        self.stdout.write(
            self.style.SUCCESS(f"Relevé des absences de démonstration prêt : {created} créé.")
        )

    def charger(self, auteur, valideur) -> None:
        ce_mois = timezone.localdate().replace(day=1)
        dernier = (ce_mois - timedelta(days=1)).replace(day=1)

        def injustifiee(matricule, mois, semaine, du, au, motif, statut="validee"):
            self.absence(auteur, valideur, matricule, "INJ", jour(mois, semaine, du),
                         jour(mois, semaine, au), motif, (statut,))  # fmt: skip

        injustifiee("ARPTC/0009/2018", dernier, 1, 0, 2, "Absent trois jours, sans justificatif")
        injustifiee("ARPTC/0014/2021", dernier, 2, 1, 1, ANNULEE)
        releve = releves.soumettre(dernier, auteur)
        services.valider(releve.operation, valideur)
        absences.annuler(
            Absence.objects.get(motif=ANNULEE), "Mission retrouvée au registre.", auteur
        )
        injustifiee("ARPTC/0011/2022", dernier, 2, 3, 4, "Signalé après la clôture du mois")
        injustifiee("ARPTC/0014/2021", ce_mois, 1, 0, 0, "Absent le lundi")
        injustifiee("ARPTC/0016/2026", ce_mois, 2, 1, 1, "Nouvelle absence signalée", "soumise")
