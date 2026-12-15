"""Demo agents for « Paie › Calcul » (base salary plan 4.1, seniority bonus plan 3.1, family
allowances plan 4.1, deductions plan 4.1): in the current month, one is hired on the 10th, one
leaves on the 10th, one is promoted on the 16th and has two days of unjustified absence, one
reaches six years of seniority on the 20th, and one has seven children. Every demo agent has a CNSS
number but the one just hired. The other cases (sickness, maternity, a wife, a missing amount) are
in the demo agents already. Refuses to run when DEBUG is off; running it twice changes nothing."""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents import absences
from apps.agents.management.commands.create_demo_agents import AGENTS as AUTRES_AGENTS
from apps.agents.models import (
    Affectation,
    AffiliationCNSS,
    Agent,
    Classement,
    Contrat,
    Enfant,
    Sortie,
)
from apps.referentiels.models import (
    Echelon,
    Fonction,
    MotifSortie,
    TypeAbsence,
    TypeContrat,
    UniteOrganisationnelle,
)
from apps.validations import services

SAISIE, VALIDATION = "demo.personnel", "demo.chef-personnel"

# number in the matricule, name, sex, birth, hiring date (None: the 10th of this month), grade
AGENTS = [
    ("0018", ("Kitenge", "Mulamba", "Sarah"), "F", date(1996, 3, 8), None, "AGM"),
    ("0019", ("Ngandu", "Tshilombo", "Daniel"), "M", date(1984, 11, 2), date(2018, 2, 1), "AT1"),
    ("0020", ("Lukusa", "Mbombo", "Grâce"), "F", date(1990, 7, 19), date(2019, 9, 2), "AT1"),
]
ANNIVERSAIRE = ("0021", ("Tshimanga", "Kalonji", "Joël"), "M", date(1991, 5, 23), "AGM")
PARENT = (
    "0022", ("Mbala", "Nzuzi", "Thérèse"), "F", date(1983, 4, 12), date(2015, 3, 2), "AT1",
)  # fmt: skip
ENFANTS = [
    ("Josué", "M", date(2008, 2, 14)), ("Ruth", "F", date(2010, 6, 3)),
    ("Samuel", "M", date(2012, 1, 27)), ("Esther", "F", date(2014, 9, 9)),
    ("David", "M", date(2016, 11, 18)), ("Naomi", "F", date(2019, 4, 30)),
    ("Élie", "M", date(2022, 8, 5)),
]  # fmt: skip
PROMOTION = "ATP"


class Command(BaseCommand):
    help = (
        "Charge cinq agents fictifs pour la paie du mois : une entrée, une sortie, une "
        "promotion avec deux jours d'absence injustifiée, un anniversaire d'engagement, une mère "
        "de sept enfants. Donne un numéro CNSS aux agents fictifs, sauf au dernier engagé. Exécute "
        "d'abord create_demo_absences. Développement uniquement : refuse de s'exécuter quand "
        "DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Agents de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_sorties", stdout=self.stdout)  # the exit reasons
        call_command("create_demo_absences", stdout=self.stdout)
        crees = 0
        mois = timezone.localdate().replace(day=1)
        if not Agent.objects.filter(matricule__startswith="ARPTC/0018/").exists():
            with transaction.atomic():
                entree, sortie, promue = (self.agent(mois, *ligne) for ligne in AGENTS)
                self.sortir(sortie, mois)
                self.promouvoir(promue, mois)
                self.absenter(promue, mois)
            crees = len(AGENTS)
        numero, noms, sexe, naissance, grade = ANNIVERSAIRE
        if not Agent.objects.filter(matricule__startswith=f"ARPTC/{numero}/").exists():
            with transaction.atomic():
                engage = mois.replace(year=mois.year - 6, day=20)
                self.agent(mois, numero, noms, sexe, naissance, engage, grade)
            crees += 1
        if not Agent.objects.filter(matricule__startswith=f"ARPTC/{PARENT[0]}/").exists():
            with transaction.atomic():
                parent = self.agent(mois, *PARENT)
                for prenom, sexe_enfant, ne_le in ENFANTS:
                    Enfant.objects.create(
                        agent=parent, nom="Mbala", postnom="Nzuzi", prenom=prenom,
                        sexe=sexe_enfant, date_naissance=ne_le, lieu_naissance="Kinshasa",
                    )  # fmt: skip
            crees += 1
        numeros = self.affilier()
        self.stdout.write(
            self.style.SUCCESS(
                f"Agents de démonstration pour le calcul : {crees} créés, {numeros} numéros CNSS."
            )
        )

    def affilier(self) -> int:
        """A number from the hiring date to every demo agent with a contract, never to another:
        the one hired this month (the first of AGENTS) stays pending."""
        anciens = [ligne[0] for ligne in AUTRES_AGENTS]
        nouveaux = [ligne[0] for ligne in (*AGENTS[1:], ANNIVERSAIRE, PARENT)]
        agents = [
            *Agent.objects.filter(matricule__in=anciens, affiliation_cnss=None),
            *(a for numero in nouveaux for a in Agent.objects.filter(
                matricule__startswith=f"ARPTC/{numero}/", affiliation_cnss=None)),
        ]  # fmt: skip
        numeros = 0
        with transaction.atomic():
            for agent in agents:
                if agent.date_engagement is None:
                    continue
                _, numero, annee = agent.matricule.split("/")
                AffiliationCNSS.objects.create(
                    agent=agent, numero=f"01-{annee}-{numero}",
                    date_affiliation=agent.date_engagement,
                )  # fmt: skip
                numeros += 1
        return numeros

    def echelon(self, code: str, jour: date) -> Echelon:
        return Echelon.objects.ouvertes(jour).get(grade__code=code, numero=1)

    def agent(self, mois, numero, noms, sexe, naissance, engage, grade) -> Agent:
        debut = engage or mois.replace(day=10)
        nom, postnom, prenom = noms
        agent = Agent.objects.create(
            matricule=f"ARPTC/{numero}/{debut.year}", nom=nom, postnom=postnom, prenom=prenom,
            sexe=sexe, date_naissance=naissance, lieu_naissance="Kinshasa",
        )  # fmt: skip
        Contrat.objects.create(
            agent=agent, type_contrat=TypeContrat.objects.ouvertes(debut).get(code="CDI"),
            date_debut=debut,
        )  # fmt: skip
        Affectation.objects.create(
            agent=agent,
            unite=UniteOrganisationnelle.objects.ouvertes(debut).get(code="DAF-FIN-CPT"),
            fonction=Fonction.objects.ouvertes(debut).get(code="CPT"),
            date_effet=debut,
        )
        # The grid changed in 2025: an agent hired before holds an échelon of the new one.
        Classement.objects.create(agent=agent, echelon=self.echelon(grade, debut), date_effet=debut)
        reforme = date(2025, 1, 1)
        if debut < reforme:
            nouvel = self.echelon(grade, reforme)
            if nouvel.pk != self.echelon(grade, debut).pk:
                Classement.objects.create(agent=agent, echelon=nouvel, date_effet=reforme,
                                          reference_decision="DEC/DG/2025/001",
                                          date_decision=reforme)  # fmt: skip
        self.stdout.write(f"créé  {agent}")
        return agent

    def sortir(self, agent: Agent, mois: date) -> None:
        jour = mois.replace(day=10)
        Sortie.objects.create(
            agent=agent, motif=MotifSortie.objects.ouvertes(jour).get(code="DEM"),
            date_sortie=jour, reference_decision=f"DEC/DG/{mois.year}/901", date_decision=mois,
        )  # fmt: skip

    def promouvoir(self, agent: Agent, mois: date) -> None:
        jour = mois.replace(day=16)
        Classement.objects.create(
            agent=agent, echelon=self.echelon(PROMOTION, jour), date_effet=jour,
            reference_decision=f"DEC/DG/{mois.year}/902", date_decision=mois,
        )  # fmt: skip

    def absenter(self, agent: Agent, mois: date) -> None:
        """The first Tuesday and Wednesday of the month, through the real circuit."""
        comptes = get_user_model().objects.in_bulk([SAISIE, VALIDATION], field_name="username")
        debut = mois + timedelta(days=(1 - mois.weekday()) % 7)
        row = absences.enregistrer(
            agent,
            {
                "type": TypeAbsence.objects.ouvertes(debut).get(code="INJ"),
                "date_debut": debut,
                "date_fin": debut + timedelta(days=1),
                "motif": "Absente sans justification",
            },
            [],
            comptes[SAISIE],
        )
        operation = services.soumettre(row.operation, comptes[SAISIE])
        services.valider(operation, comptes[VALIDATION])
