"""Demo final settlements (final settlement plan 4.1): a death on the 5th of the month in
progress, with what the agent still owed a bank (bank loan deductions plan 4.1), then a décompte to
pay, one to validate, and an exit left to settle. Needs
create_demo_periodes. Refuses to run when DEBUG is off; does nothing once a décompte exists, so
running it twice changes nothing."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.agents.management.commands.create_demo_agents import Command as DemoAgents
from apps.agents.models import Agent
from apps.paie import decomptes, prets
from apps.paie.management.commands.create_demo_prets import preter_banque
from apps.paie.models import CausePret, DecompteFinal, PeriodePaie, RubriquePaie
from apps.validations import services

USERS = ("demo.remuneration", "demo.chef-remuneration")
# create_demo_calcul already makes Ngandu (0019) leave in the month in progress.
DECES = {"matricule": "ARPTC/0022/2015", "motif": "DCD", "reference_decision": "DEC/DG/2026/212",
         "document": ("ADC", "Acte de décès Mbala.pdf")}  # fmt: skip
# What the agent who died still owed a bank, as for create_demo_prets.BANCAIRE.
BANCAIRE_DECES = ("ARPTC/0022/2015", ("BIK", "CEQ"), 850, 1, "CR/2023/0388",
                  "Courrier de la banque du 07/12/2026 : solde après le décès")  # fmt: skip
# matricule, the lines, validated or not
DECOMPTES = [
    ("ARPTC/0009/2018", [("IND-FIN", 1500, "Décision DEC/DG/2026/170, fin de carrière")], True),
    ("ARPTC/0019/2018", [("IND-PRE", 400, "Dispense de préavis, accord du DG")], False),
]


class Command(BaseCommand):
    help = (
        "Charge des décomptes finals de démonstration. Demande create_demo_periodes. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Décomptes de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        users = get_user_model().objects.filter(agent__isnull=False).in_bulk(
            USERS, field_name="username"
        )  # fmt: skip
        if len(users) != len(USERS) or not PeriodePaie.objects.exists():
            raise CommandError(
                "Lancez d'abord create_demo_users, create_demo_agents et create_demo_periodes."
            )
        sorties = crees = 0
        if not DecompteFinal.objects.exists():
            auteur, chef = (users[nom] for nom in USERS)
            mois = prets.prochain_mois()
            with transaction.atomic():
                sorties = DemoAgents(stdout=self.stdout).sortie(DECES, mois.replace(day=5))
                preter_banque(auteur, chef, *BANCAIRE_DECES, CausePret.DECES)
                crees = sum(self.saisir(auteur, chef, *ligne) for ligne in DECOMPTES)
        self.stdout.write(
            self.style.SUCCESS(
                f"Décomptes finals de démonstration : {crees} créés, {sorties} décès."
            )
        )

    @staticmethod
    def saisir(auteur, chef, matricule, lignes, valide) -> int:
        agent = Agent.objects.filter(matricule=matricule).first()
        sortie = agent and decomptes.sortie_de(agent)
        if sortie is None:
            return 0
        valeurs = {
            "jours_conge": decomptes.proposition(sortie).jours,
            "lignes": [
                {"rubrique": RubriquePaie.objects.get(code=code).pk, "montant": m, "motif": motif}
                for code, m, motif in lignes
            ],
        }
        decompte = decomptes.saisir(agent, valeurs, auteur)
        if valide:
            services.valider(decompte.operation, chef)
        return 1
