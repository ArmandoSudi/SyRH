"""Demo months of pay (pay period plan 4.2): the two months before this one closed through the
real circuit, with their figures, and this one in progress. Loads first what the closing needs: the
demo scales, the agents of create_demo_calcul and the statement (payroll run plan 4.1). Adds the
header of the payslips (payslip plan 4.1). Once both are closed, the hiring date of one agent is
corrected by hand: the anomaly of the control report (control report plan 4.1). Another is promoted
from the first day of the last month closed, through the circuit: an adjustment (retroactive
adjustments plan 4.1; the absences that create_demo_releves corrects give two others, once this
month's statement is validated). Refuses to run when DEBUG is off; does nothing once a month of pay
exists, so running it twice changes nothing."""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents.management.commands.create_demo_agents import Command as DemoAgents
from apps.agents.models import Agent, Classement, Contrat
from apps.agents.validation import ouvrir_operation
from apps.paie import periodes
from apps.paie.models import PeriodePaie
from apps.referentiels.models import Echelon
from apps.validations import services

ENGAGE_PLUS_TOT = "ARPTC/0013/2019"  # hired a year earlier than recorded
PROMU_EN_RETARD, GRADE = "ARPTC/0007/2015", "AGM"
COMPTES = ("demo.remuneration", "demo.chef-remuneration", "demo.direction")


class Command(BaseCommand):
    help = (
        "Charge des mois de paie de démonstration. Développement uniquement : refuse de "
        "s'exécuter quand DEBUG est désactivé. Demande create_demo_users et create_demo_agents."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Mois de paie de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        if PeriodePaie.objects.exists():
            self.stdout.write(self.style.SUCCESS("Mois de paie de démonstration : 0 créés."))
            call_command("create_demo_en_tete", stdout=self.stdout)
            return

        comptes = {
            user.username: user
            for user in get_user_model().objects.filter(username__in=COMPTES, agent__isnull=False)
        }
        manquants = [nom for nom in COMPTES if nom not in comptes]
        if manquants:
            raise CommandError(
                f"Comptes absents ou sans agent : {', '.join(manquants)}. Lancez d'abord "
                "create_demo_users puis create_demo_agents."
            )
        auteur, chef, directeur = (comptes[nom] for nom in COMPTES)

        call_command("create_demo_baremes", stdout=self.stdout)
        call_command("create_demo_calcul", stdout=self.stdout)
        # Last month closes once its statement is validated (variable items D4).
        call_command("create_demo_releves", stdout=self.stdout)
        mois = timezone.localdate().replace(day=1)
        precedent = (mois - timedelta(days=1)).replace(day=1)
        avant = (precedent - timedelta(days=1)).replace(day=1)
        with transaction.atomic():
            for clos in (avant, precedent):
                periode = periodes.demarrer(periodes.ouvrir(clos, auteur), auteur)
                operation = services.valider(periodes.soumettre(periode, auteur).operation, chef)
                if operation.statut == services.S.A_APPROUVER:  # unless its rule is off
                    services.valider(operation, directeur)
            periodes.demarrer(periodes.ouvrir(mois, auteur), auteur)
            contrat = Contrat.objects.filter(agent__matricule=ENGAGE_PLUS_TOT).earliest(
                "date_debut"
            )
            contrat.date_debut = contrat.date_debut.replace(year=contrat.date_debut.year - 1)
            contrat.save()
            self.promouvoir(precedent, directeur)
        self.stdout.write(self.style.SUCCESS("Mois de paie de démonstration : 3 créés."))
        call_command("create_demo_en_tete", stdout=self.stdout)

    def promouvoir(self, jour: date, directeur) -> None:
        """A promotion decided after the month it starts with was closed."""
        comptes = get_user_model().objects.in_bulk(
            ["demo.carriere", "demo.chef-bureau-carriere"], field_name="username"
        )
        auteur, chef = comptes["demo.carriere"], comptes["demo.chef-bureau-carriere"]
        agent = Agent.objects.get(matricule=PROMU_EN_RETARD)
        decision = timezone.localdate()
        row = Classement(
            agent=agent, date_effet=jour, date_decision=decision,
            reference_decision=f"DEC/DG/{decision.year}/905",
            echelon=Echelon.objects.ouvertes(jour).get(grade__code=GRADE, numero=1),
            cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, auteur)
        demo, nom = DemoAgents(stdout=self.stdout), "Décision de promotion Tshibangu.pdf"
        recipe = ("pdf", "Décision de promotion", "Didier Tshibangu", "Agent de maîtrise")
        demo.document(agent, "DEC", nom, decision, recipe, None)
        demo.lien(agent, nom, "classement", jour)
        operation = services.valider(services.soumettre(operation, auteur), chef)
        if operation.statut == services.S.A_APPROUVER:
            services.valider(operation, directeur)
