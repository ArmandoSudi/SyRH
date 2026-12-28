"""Demo agents for « Paie › Calcul » (base salary plan 4.1, seniority bonus plan 3.1, family
allowances plan 4.1, deductions plan 4.1, variable items plan 5.1). In the current month:

- one is hired on the 10th, one leaves on the 10th;
- one is promoted on the 16th and has two days of unjustified absence;
- one reaches six years of seniority on the 20th, one has seven children;
- one has an interim from the 10th to the 24th, 10 % withheld by a decision for two months, and an
  evening of overtime in two bands. Overtime cannot be in the future: before the first Thursday is
  over, there is none;
- one is hired on the 1st without a grade: « À compléter », so the month cannot be closed before
  Gestion de carrière gives them one (payroll run plan 4.1).

Every demo agent can be computed in the earlier months. Every one has a CNSS number but the one just
hired; that of the sixth anniversary starts this month, so the months before are caught up (payroll
run D15). The other cases (sickness, maternity, a wife) are in the demo agents already. Refuses to
run when DEBUG is off; running it twice changes nothing."""

from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents import absences, heures_sup
from apps.agents.management.commands.create_demo_agents import AGENTS as AUTRES_AGENTS
from apps.agents.management.commands.create_demo_agents import demo_file
from apps.agents.models import (
    Affectation,
    AffiliationCNSS,
    Agent,
    Classement,
    Contrat,
    Enfant,
    Interim,
    Sanction,
    Sortie,
)
from apps.referentiels.models import (
    Echelon,
    Fonction,
    MotifSortie,
    TypeAbsence,
    TypeContrat,
    TypeSanction,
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
VARIABLES = (
    "0023", ("Ilunga", "Banza", "Béatrice"), "F", date(1988, 10, 2), date(2016, 5, 2), "AT1",
)  # fmt: skip
SANS_GRADE = ("0024", ("Mulongo", "Kabwe", "Rachel"), "F", date(1997, 1, 15))
REFORME = date(2025, 1, 1)  # the new grid of create_demo_classification


class Command(BaseCommand):
    help = (
        "Charge sept agents fictifs pour la paie du mois : une entrée, une sortie, une "
        "promotion avec deux jours d'absence injustifiée, un anniversaire d'engagement, une mère "
        "de sept enfants, un agent avec des heures supplémentaires, un intérim et une retenue sur "
        "décision, une agente encore sans grade. Donne un numéro CNSS aux agents fictifs, sauf "
        "aux deux derniers engagés. Exécute "
        "d'abord create_demo_heures_sup et create_demo_sanctions. Développement "
        "uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Agents de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_sorties", stdout=self.stdout)  # the exit reasons
        call_command("create_demo_sanctions", stdout=self.stdout)
        call_command("create_demo_heures_sup", stdout=self.stdout)  # the absences, the bands' rates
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
        if not Agent.objects.filter(matricule__startswith=f"ARPTC/{VARIABLES[0]}/").exists():
            with transaction.atomic():
                agent = self.agent(mois, *VARIABLES)
                self.remplacer(agent, mois)
                self.retenir(agent, mois)
            crees += 1
        if not Agent.objects.filter(matricule__startswith=f"ARPTC/{SANS_GRADE[0]}/").exists():
            with transaction.atomic():
                self.agent(mois, *SANS_GRADE, mois, None)
            crees += 1
        self.reclasser()
        self.heures(mois)
        numeros = self.affilier(mois)
        self.stdout.write(
            self.style.SUCCESS(
                f"Agents de démonstration pour le calcul : {crees} créés, {numeros} numéros CNSS."
            )
        )

    def reclasser(self) -> None:
        """Into the grid of 2025, the demo agents who held only a grade it closed."""
        for agent in Agent.objects.filter(matricule__in=[ligne[0] for ligne in AUTRES_AGENTS]):
            classement = agent.classement_au(timezone.localdate())
            if classement is None or classement.echelon.grade.date_fermeture is None:
                continue
            Classement.objects.create(
                agent=agent, echelon=self.echelon(classement.echelon.grade.code, REFORME),
                date_effet=REFORME, reference_decision="DEC/DG/2025/001", date_decision=REFORME,
            )  # fmt: skip

    def affilier(self, mois: date) -> int:
        """A number from the hiring date to every demo agent with a contract, never to another:
        the one hired this month (the first of AGENTS) stays pending, and so does SANS_GRADE."""
        anciens = [ligne[0] for ligne in AUTRES_AGENTS]
        nouveaux = [ligne[0] for ligne in (*AGENTS[1:], ANNIVERSAIRE, PARENT, VARIABLES)]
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
                tardive = numero == ANNIVERSAIRE[0]
                AffiliationCNSS.objects.create(
                    agent=agent, numero=f"01-{annee}-{numero}",
                    date_affiliation=mois if tardive else agent.date_engagement,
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
        self.stdout.write(f"créé  {agent}")
        if grade is None:
            return agent
        # The grid changed in 2025: an agent hired before holds an échelon of the new one.
        Classement.objects.create(agent=agent, echelon=self.echelon(grade, debut), date_effet=debut)
        if debut < REFORME:
            nouvel = self.echelon(grade, REFORME)
            if nouvel.pk != self.echelon(grade, debut).pk:
                Classement.objects.create(agent=agent, echelon=nouvel, date_effet=REFORME,
                                          reference_decision="DEC/DG/2025/001",
                                          date_decision=REFORME)  # fmt: skip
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

    def remplacer(self, agent: Agent, mois: date) -> None:
        """An interim of a vacant post, over part of the month."""
        debut = mois.replace(day=10)
        Interim.objects.create(
            agent=agent,
            unite=UniteOrganisationnelle.objects.ouvertes(debut).get(code="DT-TEL-RES"),
            fonction=Fonction.objects.ouvertes(debut).get(code="CS"),
            date_debut=debut, date_fin=mois.replace(day=24),
            reference_decision=f"DEC/DG/{mois.year}/903", date_decision=mois,
        )  # fmt: skip

    def retenir(self, agent: Agent, mois: date) -> None:
        Sanction.objects.create(
            agent=agent, type=TypeSanction.objects.ouvertes(mois).get(code="RET"),
            date_effet=mois, motif="Matériel perdu", taux_retenue=10, mois_retenue=2,
            reference_decision=f"DEC/DG/{mois.year}/904", date_decision=mois,
        )  # fmt: skip

    def heures(self, mois: date) -> None:
        """The evening of the first Thursday, from 17:00 to 20:00, once it is over."""
        agent = Agent.objects.get(matricule__startswith=f"ARPTC/{VARIABLES[0]}/")
        jeudi = mois + timedelta(days=(3 - mois.weekday()) % 7)
        if jeudi >= timezone.localdate() or agent.heures_sup.exists():
            return
        comptes = get_user_model().objects.in_bulk([SAISIE, VALIDATION], field_name="username")
        data = {
            "date": jeudi, "heure_debut": time(17), "heure_fin": time(20),
            "travail": "Clôture des comptes", "date_autorisation": jeudi - timedelta(days=2),
            "autorise_par": "Le chef de service",
        }  # fmt: skip
        recipe = ("pdf", "Autorisation d'heures supplémentaires", data["travail"],
                  f"Le {jeudi:%d/%m/%Y}")  # fmt: skip
        fichier = ContentFile(demo_file(recipe), name=f"Autorisation {jeudi:%Y-%m-%d}.pdf")
        with transaction.atomic():
            for row in heures_sup.enregistrer([agent], data, fichier, comptes[SAISIE]):
                services.valider(row.operation, comptes[VALIDATION])
                self.stdout.write(f"créé  {row}")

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
