"""Demo day labourers (day labourers, group 5), entered by demo.personnel: two in progress, one
finished last month and one awaiting demo.chef-personnel. Last month's statement is validated, with
a day added since; this month's working days are ticked up to yesterday. Runs once: nothing is added
when day labourers exist.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.agents.jours_paie import fin_du_mois
from apps.agents.management.commands.create_demo_absences import AUTEUR, VALIDEUR
from apps.agents.models import Agent
from apps.journaliers import jours
from apps.journaliers.models import Engagement, Journalier
from apps.journaliers.services import registre
from apps.validations import services as circuit


class Command(BaseCommand):
    help = (
        "Charge des journaliers fictifs pour la démonstration. Exécute d'abord "
        "create_demo_agents ; les comptes demo.personnel et demo.chef-personnel doivent exister "
        "(create_demo_users). Développement uniquement : refuse de s'exécuter quand DEBUG est "
        "désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Journaliers de démonstration refusés : DEBUG est désactivé. Cette commande est "
                "réservée au développement."
            )
        call_command("create_demo_agents", stdout=self.stdout)
        if not Journalier.objects.exists():
            with transaction.atomic():
                self.charger()
        self.stdout.write(
            self.style.SUCCESS(
                f"Journaliers de démonstration prêts : {Journalier.objects.count()}."
            )
        )

    def charger(self) -> None:
        User = get_user_model()
        self.auteur = User.objects.get(username=AUTEUR)
        self.valideur = User.objects.get(username=VALIDEUR)
        aujourdhui = timezone.localdate()
        ce_mois = aujourdhui.replace(day=1)
        dernier = (ce_mois - timedelta(days=1)).replace(day=1)  # last month
        fin_dernier = fin_du_mois(dernier)

        jardin = self.engagement(
            ("Makiese", "Nlandu", "Trésor", "M", date(1994, 3, 18), "Mbanza-Ngungu"),
            "Entretien des jardins", "ARPTC/0011/2022", dernier, aujourdhui + timedelta(days=45),
            "12.50")  # fmt: skip
        nettoyage = self.engagement(
            ("Bolumbu", "Ekila", "Solange", "F", date(1989, 7, 2), "Mbandaka"),
            "Nettoyage des bureaux", "ARPTC/0014/2021", dernier + timedelta(days=9),
            aujourdhui + timedelta(days=20), "10")  # fmt: skip
        archives = self.engagement(
            ("Kasongo", "Mwamba", "Patient", "M", date(1997, 12, 9), "Kamina"),
            "Manutention des archives", "ARPTC/0014/2021", dernier, dernier + timedelta(days=13),
            "15")  # fmt: skip
        self.engagement(("Lusamba", "Kabeya", "Naomie", "F", date(1999, 1, 27), "Tshikapa"),
                        "Accueil", "ARPTC/0011/2022", aujourdhui, aujourdhui + timedelta(days=30),
                        "12", valider=False)  # fmt: skip

        for engagement in (jardin, nettoyage, archives):
            self.prester(engagement, dernier, min(engagement.date_fin, fin_dernier))
        releve = jours.soumettre(dernier, self.auteur)
        circuit.valider(releve.operation, self.valideur)
        # A Sunday worked, ticked after the statement: a correction of this month's.
        dimanche = fin_dernier - timedelta(days=(fin_dernier.weekday() + 1) % 7)
        self.cocher(jardin, [dimanche])
        for engagement in (jardin, nettoyage):
            self.prester(engagement, ce_mois, aujourdhui - timedelta(days=1))

    def prester(self, engagement: Engagement, debut: date, fin: date) -> None:
        """Tick the engagement's days from Monday to Friday."""
        debut = max(debut, engagement.date_debut)
        periode = (debut + timedelta(days=n) for n in range((fin - debut).days + 1))
        self.cocher(engagement, [jour for jour in periode if jour.weekday() < 5])

    def cocher(self, engagement: Engagement, dates: list[date]) -> None:
        refus = jours.enregistrer(
            {engagement.journalier_id: dict.fromkeys(dates, True)}, self.auteur
        )
        if refus:
            raise CommandError(str(refus))

    def engagement(self, personne, tache, agent, debut, fin, taux, valider=True) -> Engagement:
        """In the service of `agent`."""
        champs = ("nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance")
        journalier = registre.ajouter_personne(dict(zip(champs, personne, strict=True)), {
            "unite": Agent.objects.get(matricule=agent).affectation_au(debut).unite,
            "tache": tache,
            "taux": Decimal(taux),
            "date_debut": debut,
            "date_fin": fin,
        }, self.auteur, True)  # fmt: skip
        engagement = journalier.engagements.get()
        if valider:
            circuit.valider(engagement.operation, self.valideur)
        self.stdout.write(f"créé  {engagement}")
        return engagement
