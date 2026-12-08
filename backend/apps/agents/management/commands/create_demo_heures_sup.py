"""Demo overtime (overtime, group 5), entered by demo.personnel:

- these last days: an evening and a Sunday, validated, a Saturday night shared by two agents,
  validated, and an evening awaiting demo.chef-personnel;
- last month, whose statement is already validated: a Saturday night entered late, then an
  evening past the demo ceiling, which waits for the Direction RH.

It also opens demo rates and a demo ceiling of 10 hours: invented values, none comes from the
ARPTC. Runs once: nothing is added when entries exist.
"""

from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import CommandError, call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.agents import heures_sup
from apps.agents.models import Agent, HeuresSup
from apps.referentiels.management.commands.create_demo_sorties import OUVERTURE
from apps.referentiels.models import Cle, MajorationHeures, Parametre
from apps.validations import services

from .create_demo_absences import AUTEUR, VALIDEUR
from .create_demo_agents import demo_file
from .create_demo_releves import jour

MAJORATIONS = {"jour": 30, "nuit": 60, "repos": 100, "ferie": 100}
PLAFOND = 10


def dernier(rang: int) -> date:
    """The last such weekday (0 for Monday) before today."""
    hier = timezone.localdate() - timedelta(days=1)
    return hier - timedelta(days=(hier.weekday() - rang) % 7)


class Command(BaseCommand):
    help = (
        "Charge des heures supplémentaires fictives pour la démonstration, avec des majorations "
        "et un plafond inventés. Exécute d'abord create_demo_releves ; les comptes "
        "demo.personnel et demo.chef-personnel doivent exister (create_demo_users). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Heures supplémentaires de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_releves", stdout=self.stdout)
        with transaction.atomic():
            self.ouvrir_parametres()
            if not HeuresSup.objects.exists():
                self.charger()
        self.stdout.write(
            self.style.SUCCESS(
                f"Heures supplémentaires de démonstration prêtes : {HeuresSup.objects.count()}."
            )
        )

    def ouvrir_parametres(self) -> None:
        for tranche, taux in MAJORATIONS.items():
            if not MajorationHeures.objects.filter(tranche=tranche).exists():
                MajorationHeures.objects.create(
                    tranche=tranche, taux=taux, date_ouverture=OUVERTURE
                )
        if not Parametre.objects.filter(cle=Cle.PLAFOND_HEURES_SUP).exists():
            Parametre.objects.create(
                cle=Cle.PLAFOND_HEURES_SUP, valeur=PLAFOND, date_ouverture=OUVERTURE
            )

    def charger(self) -> None:
        User = get_user_model()
        self.auteur = User.objects.get(username=AUTEUR)
        self.valideur = User.objects.get(username=VALIDEUR)
        aujourdhui = timezone.localdate()
        mois_dernier = (aujourdhui.replace(day=1) - timedelta(days=1)).replace(day=1)

        def du_mois_dernier(semaine, rang):
            return aujourdhui + timedelta(days=jour(mois_dernier, semaine, rang))

        inspection, stock = ["ARPTC/0011/2022"], ["ARPTC/0014/2021", "ARPTC/0016/2026"]
        self.heures(stock[:1], du_mois_dernier(2, 5), 20, 2, "Migration du serveur de fichiers")
        self.heures(stock[:1], du_mois_dernier(3, 3), 18, 23, "Reprise après la migration")
        self.heures(inspection, dernier(4), 17, 20, "Rapport de contrôle des opérateurs")
        self.heures(stock, dernier(5), 20, 2, "Inventaire de fin d'année")
        self.heures(stock[1:], dernier(6), 9, 13, "Saisie de l'inventaire")
        self.heures(inspection, dernier(2), 17, 19, "Préparation de la mission", valider=False)

    def heures(self, matricules, jour_, debut, fin, travail, valider=True) -> None:
        agents = list(Agent.objects.filter(matricule__in=matricules))
        autorisation = jour_ - timedelta(days=2)
        recipe = ("pdf", "Autorisation d'heures supplémentaires", travail,
                  f"Le {jour_:%d/%m/%Y}")  # fmt: skip
        fichier = ContentFile(demo_file(recipe), name=f"Autorisation {jour_:%Y-%m-%d}.pdf")
        data = {"date": jour_, "heure_debut": time(debut), "heure_fin": time(fin),
                "travail": travail, "date_autorisation": autorisation,
                "autorise_par": "Le chef de service"}  # fmt: skip
        for row in heures_sup.enregistrer(agents, data, fichier, self.auteur):
            if valider:
                row.operation = services.valider(row.operation, self.valideur)
            self.stdout.write(f"créé  {row} ({row.statut})")
