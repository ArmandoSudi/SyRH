"""Demo sessions of the demo catalogue, past, running and to come, with agents validated,
waiting and rejected (training sessions D1 to D9). Posts two agents at the Service Formation for
demo.formation and its chef, hired this month. Needs create_demo_agents. Refuses to run when DEBUG
is off; does nothing once sessions exist."""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents.models import Agent
from apps.formation import plans, resultats, sessions
from apps.formation.models import Besoin, Formation, Organisme, PlanFormation, Session
from apps.referentiels.models import UniteOrganisationnelle
from apps.social.management.commands.create_demo_bons import poster
from apps.validations import services

SERVICE = [
    ("demo.chef-formation", ("Kabila", "Mwanza", "Christine"), "F", date(1980, 5, 9), "CS", "CDP"),
    ("demo.formation", ("Tshala", "Ngoma", "Joël"), "M", date(1992, 11, 23), "ASS", "AT2"),
]
VALIDE, REJETE, ATTENTE = "validée", "rejetée", "attente"
# training, organisation, town, country, first and last day from today, hours, cost, currency, rate,
# places, agents by number in the matricule and what becomes of their enrolment
SESSIONS = [
    ("Excel avancé", "ARPTC, formateurs internes", "Kinshasa", "RD Congo", -45, -41, 21,
     "0", "USD", None, 12, [("0002", VALIDE), ("0007", VALIDE), ("0011", VALIDE)]),
    ("Passation des marchés publics", "Cabinet Savoirs Plus", "Lubumbashi", "RD Congo", -20, -16,
     40, "11200000", "CDF", "2800", None, [("0004", VALIDE), ("0014", VALIDE)]),
    ("Sécurité des systèmes d'information", "Institut du Fleuve", "Kinshasa", "RD Congo", -2, 3,
     35, "3600", "USD", None, 10, [("0003", VALIDE), ("0017", VALIDE)]),
    ("Gestion du spectre des fréquences", "Académie internationale des télécoms", "Genève",
     "Suisse", 25, 36, 80, "18500", "USD", None, 3,
     [("0001", ATTENTE), ("0015", ATTENTE), ("0013", REJETE)]),
]  # fmt: skip
# training, agents, forecast cost in USD, priority
PLAN = [
    ("Excel avancé", 12, 500, "normale"),
    ("Passation des marchés publics", 4, 4500, "haute"),
    ("Sécurité des systèmes d'information", 6, 6000, "haute"),
    ("Anglais professionnel", 15, 3000, "normale"),
]
MOTIF_REJET = "Son service ne peut pas s'en passer pendant ces deux semaines."


class Command(BaseCommand):
    help = (
        "Charge des sessions de formation fictives, pour la démonstration. Demande "
        "create_demo_users et create_demo_agents. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Sessions de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_formations", stdout=self.stdout)
        creees = 0
        with transaction.atomic():
            poster(SERVICE, "DRH-FOR", self.stdout.write)
            if not PlanFormation.objects.exists():
                self.planifier()
            if not Session.objects.exists():
                creees = self.creer()
        self.stdout.write(self.style.SUCCESS(f"Sessions de démonstration : {creees} créées."))

    def planifier(self) -> None:
        """The needs and an approved plan for each year of the sessions; next year's waits for the
        chef (training plan)."""
        compte = get_user_model().objects.get
        auteur, chef = compte(username="demo.formation"), compte(username="demo.chef-formation")
        jour = timezone.localdate()
        annees = {(jour + timedelta(days=s[4])).year for s in SESSIONS} | {jour.year, jour.year + 1}
        services_ = UniteOrganisationnelle.objects.filter(type="service").order_by("code")
        for annee in sorted(annees):
            for n, (intitule, agents, _, priorite) in enumerate(PLAN):
                Besoin.objects.create(
                    annee=annee, unite=services_[n % len(services_)], agents=agents,
                    formation=Formation.objects.get(intitule=intitule), priorite=priorite,
                    cree_par=auteur, modifie_par=auteur,
                )  # fmt: skip
            plan = plans.creer(annee, auteur)
            couts = {intitule: Decimal(cout) for intitule, _, cout, _ in PLAN}
            plans.enregistrer(plan, [
                {"formation": li.formation, "agents": li.agents,
                 "cout": couts[li.formation.intitule], "trimestre": n % 4 + 1}
                for n, li in enumerate(plan.lignes.select_related("formation"))
            ], auteur)  # fmt: skip
            plans.soumettre(plan, auteur)
            if annee <= jour.year:
                services.valider(plan.operation, chef)
                services.valider(plan.operation, compte(username="demo.direction"))

    def resultats(self, session, auteur) -> None:
        """The last agent stayed part of the time; the others passed (training results)."""
        inscriptions = list(session.inscriptions.order_by("pk"))
        lignes = [{"id": i.pk, "presence": "present", "resultat": "reussite"} for i in inscriptions]
        if len(lignes) > 1:
            lignes[-1] |= {
                "presence": "partiel", "heures_suivies": 14, "resultat": "sans_evaluation"
            }  # fmt: skip
        if lignes:
            resultats.enregistrer(session, lignes, auteur)

    def creer(self) -> int:
        compte = get_user_model().objects.get
        auteur, chef = compte(username="demo.formation"), compte(username="demo.chef-formation")
        jour = timezone.localdate()
        for (intitule, organisme, ville, pays, debut, fin, heures, cout, devise, taux, places,
             inscrits) in SESSIONS:  # fmt: skip
            session = sessions.enregistrer(
                auteur, None, formation=Formation.objects.get(intitule=intitule),
                organisme=Organisme.objects.get(nom=organisme), ville=ville, pays=pays,
                date_debut=jour + timedelta(days=debut), date_fin=jour + timedelta(days=fin),
                heures=heures, cout=Decimal(cout), devise=devise, taux=taux and Decimal(taux),
                places=places,
            )  # fmt: skip
            for numero, sort in inscrits:
                agent = Agent.objects.filter(matricule__contains=f"/{numero}/").first()
                # The demo agents' own history may keep one out of service that week.
                if agent is None or sessions.empechements(session, [agent]):
                    continue
                [inscription] = sessions.inscrire(session, [agent], auteur)
                if sort == VALIDE:
                    services.valider(inscription.operation, chef)
                elif sort == REJETE:
                    services.rejeter(inscription.operation, chef, MOTIF_REJET)
            if intitule == "Excel avancé":
                self.resultats(session, auteur)
        return len(SESSIONS)
