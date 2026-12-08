"""Demo annual leave (annual leave, group 6): opening balances and leave on agents in service.

demo.personnel records each opening balance at 1 January of this year and submits it;
demo.chef-personnel validates it. Then leave: two validated, one awaiting validation
and one beyond the balance, which goes on to the Direction RH. Dates are relative to today.
Runs once: nothing is added when an opening balance exists.
"""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents import absences
from apps.agents.models import Agent, SoldeConge
from apps.agents.validation import _rattacher
from apps.referentiels.models import TypeAbsence
from apps.validations import services
from apps.validations.models import Operation, TypeOperation

from .create_demo_absences import AUTEUR, VALIDEUR

MOTIF_SOLDE = "Reprise du registre des congés tenu sur papier."

# matricule, days left on 1 January of this year (may be negative).
SOLDES_DEMO = [
    ("ARPTC/0002/2008", "20"),
    ("ARPTC/0003/2010", "12"),
    ("ARPTC/0006/2014", "8.5"),
    ("ARPTC/0013/2019", "-2"),
    ("ARPTC/0014/2021", "15"),
]

# matricule, first and last day (days from today), reason, what happens: validee,
# soumise, or au_dela (submitted beyond the balance, validated by the superior, awaiting
# the Direction RH).
CONGES_DEMO = [
    ("ARPTC/0006/2014", -40, -36, "Congé annuel, première partie", "validee"),
    ("ARPTC/0014/2021", 35, 39, "Congé annuel, fêtes de famille", "validee"),
    ("ARPTC/0002/2008", 30, 41, "Congé annuel, visite à Matadi", "soumise"),
    ("ARPTC/0013/2019", 40, 75, "Congé annuel et voyage familial", "au_dela"),
]


class Command(BaseCommand):
    help = (
        "Charge des soldes initiaux et des congés annuels fictifs pour la démonstration, "
        "dont un congé au-delà du solde. Exécute d'abord create_demo_absences ; les comptes "
        "demo.personnel et demo.chef-personnel doivent exister (create_demo_users). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Congés de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_absences", stdout=self.stdout)
        User = get_user_model()
        auteur = User.objects.get(username=AUTEUR)
        valideur = User.objects.get(username=VALIDEUR)
        soldes = conges = 0
        if not SoldeConge.objects.exists():
            with transaction.atomic():
                soldes = sum(self.solde(auteur, valideur, *entree) for entree in SOLDES_DEMO)
                conges = sum(self.conge(auteur, valideur, *entree) for entree in CONGES_DEMO)
        self.stdout.write(
            self.style.SUCCESS(
                f"Congés de démonstration prêts : {soldes} soldes initiaux et "
                f"{conges} congés créés."
            )
        )

    def solde(self, auteur, valideur, matricule, jours) -> int:
        agent = Agent.objects.get(matricule=matricule)
        row = SoldeConge(agent=agent, annee=timezone.localdate().year, jours=Decimal(jours),
                         motif=MOTIF_SOLDE, cree_par=auteur, modifie_par=auteur)  # fmt: skip
        row.full_clean()
        row.save()
        operation = Operation.objects.create(
            type_operation=TypeOperation.SOLDE_CONGE, agent=agent, auteur=auteur,
            cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        _rattacher(row, operation, auteur)
        services.valider(services.soumettre(operation, auteur), valideur)
        self.stdout.write(f"créé  solde initial de {agent} : {jours} jours")
        return 1

    def conge(self, auteur, valideur, matricule, debut, fin, motif, suite) -> int:
        today = timezone.localdate()
        agent = Agent.objects.get(matricule=matricule)
        debut, fin = today + timedelta(days=debut), today + timedelta(days=fin)
        type_conge = TypeAbsence.objects.ouvertes(debut).get(code="CA")
        row = absences.enregistrer(agent, {"type": type_conge, "date_debut": debut,
                                           "date_fin": fin, "motif": motif},
                                   [], auteur)  # fmt: skip
        operation = services.soumettre(row.operation, auteur)
        if suite != "soumise":
            services.valider(operation, valideur)
        row.refresh_from_db()
        self.stdout.write(f"créé  {row} ({row.statut})")
        return 1
