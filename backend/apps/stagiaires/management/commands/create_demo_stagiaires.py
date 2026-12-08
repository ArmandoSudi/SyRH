"""Demo interns (interns, group 5), entered by demo.personnel: one in progress with an allowance
and an extension, one ending this week with an allowance, one finished with their certificate and
one awaiting demo.chef-personnel. Runs once: nothing is added when interns exist.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.agents.management.commands.create_demo_absences import AUTEUR, VALIDEUR
from apps.agents.models import Agent
from apps.referentiels.models import TypeStage
from apps.stagiaires import services
from apps.stagiaires.models import Stage, Stagiaire
from apps.validations import services as circuit


class Command(BaseCommand):
    help = (
        "Charge des stagiaires fictifs pour la démonstration. Exécute d'abord "
        "create_demo_agents ; les comptes demo.personnel et demo.chef-personnel doivent exister "
        "(create_demo_users). Développement uniquement : refuse de s'exécuter quand DEBUG est "
        "désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Stagiaires de démonstration refusés : DEBUG est désactivé. Cette commande est "
                "réservée au développement."
            )
        call_command("create_demo_agents", stdout=self.stdout)
        if not Stagiaire.objects.exists():
            with transaction.atomic():
                self.charger()
        self.stdout.write(
            self.style.SUCCESS(f"Stagiaires de démonstration prêts : {Stagiaire.objects.count()}.")
        )

    def charger(self) -> None:
        User = get_user_model()
        self.auteur = User.objects.get(username=AUTEUR)
        self.valideur = User.objects.get(username=VALIDEUR)
        aujourdhui = timezone.localdate()

        def jour(n: int) -> date:
            return aujourdhui + timedelta(days=n)

        prolonge = self.stage(("Mbala", "Nsimba", "Grâce", "F", date(2002, 5, 4), "Matadi"),
                              "ACA", "Université de Kinshasa", "Droit", "ARPTC/0011/2022",
                              jour(-40), jour(10), "150")  # fmt: skip
        changement = services.changer_fin(
            prolonge, jour(60), "Le mémoire n'est pas terminé.", self.auteur
        )
        circuit.valider(changement.operation, self.valideur)
        self.stage(("Ngalula", "Mutombo", "Merveille", "F", date(2000, 9, 21), "Mbuji-Mayi"),
                   "PRO", "Institut supérieur de commerce de la Gombe", "Comptabilité",
                   "ARPTC/0014/2021", jour(-60), jour(6), "120")  # fmt: skip
        fini = self.stage(("Tshibangu", "Kalonji", "Exaucé", "M", date(2001, 2, 12), "Kananga"),
                          "ACA", "Université protestante au Congo", "Informatique",
                          "ARPTC/0014/2021", jour(-65), jour(-5))  # fmt: skip
        services.attester(fini, self.auteur)
        self.stage(("Kanku", "Ilunga", "Dorcas", "F", date(2003, 11, 30), "Kinshasa"),
                   "ACA", "Université de Kinshasa", "Économie", "ARPTC/0011/2022",
                   jour(7), jour(67), valider=False)  # fmt: skip

    def stage(self, personne, type_, etablissement, filiere, encadreur, debut, fin, prime=None,
              valider=True) -> Stage:  # fmt: skip
        encadreur = Agent.objects.get(matricule=encadreur)
        champs = ("nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance")
        stagiaire = services.ajouter_stagiaire(dict(zip(champs, personne, strict=True)), {
            "type": TypeStage.objects.get(code=type_, date_fermeture=None),
            "etablissement": etablissement,
            "filiere": filiere,
            "unite": encadreur.affectation_au(debut).unite,
            "encadreur": encadreur,
            "date_debut": debut,
            "date_fin": fin,
            "prime": prime and Decimal(prime),
        }, self.auteur, True)  # fmt: skip
        stage = stagiaire.stages.get()
        if valider:
            circuit.valider(stage.operation, self.valideur)
        self.stdout.write(f"créé  {stage}")
        return stage
