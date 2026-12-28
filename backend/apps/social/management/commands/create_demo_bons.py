"""Demo care vouchers (care vouchers D27): for agents, a wife and children at several providers,
the last ones today, then three emergencies: validated, rejected and waiting. Posts two agents at
the Service Social for demo.social and its chef, hired this month: an emergency needs a superior.
Prints some of them, one twice (voucher printing D22), marks one used and cancels another (voucher
lifecycle D15). Needs create_demo_agents. Refuses to run when DEBUG is off; does nothing once
vouchers exist, so running it twice changes nothing."""

from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.management.commands.create_demo_users import COMPTES_AGENTS, lier_comptes_demo
from apps.agents.models import Affectation, Agent, Classement, Contrat
from apps.referentiels.models import Echelon, Fonction, TypeContrat, UniteOrganisationnelle
from apps.social import bons
from apps.social.models import BonDeSoins, Prestataire, TypeSoin
from apps.validations import services

USERS = ("demo.social", "demo.chef-social")
# account, name, sex, birth, function, grade
SERVICE = [
    ("demo.chef-social", ("Ngoy", "Kasongo", "Béatrice"), "F", date(1979, 8, 14), "CS", "CDP"),
    ("demo.social", ("Mpiana", "Ilunga", "Serge"), "M", date(1991, 2, 6), "ASS", "AT2"),
]
# days from today, number in the matricule, first name of the dependant, provider, care type
BONS = [
    (-21, "0002", None, "CMB", "Consultation"),
    (-17, "0001", "Marie", "HDF", "Hospitalisation"),
    (-12, "0002", "Michée", "LAB", "Analyses"),
    (-9, "0007", None, "LAB", "Analyses"),
    (-6, "0001", "Sarah", "HDF", "Consultation"),
    (-3, "0015", None, "CMB", "Consultation"),
    (0, "0004", None, "OPC", "Optique"),
    # Reaches 25 within days: the voucher ends the day before.
    (0, "0003", "Esther", "CMB", "Consultation"),
]  # fmt: skip
VALIDE, REJETE, ATTENTE = "validée", "rejetée", "attente"
# days from today of the care, matricule, dependant, provider, care type, reason, what becomes of it
URGENCES = [
    (-4, "0013", None, "HDF", "Hospitalisation",
     "Crise d'appendicite pendant la nuit, opérée aussitôt", VALIDE),
    (-3, "0007", None, "CMB", "Consultation", "Consultation urgente", REJETE),
    (-1, "0001", "Sarah", "HDF", "Consultation",
     "Forte fièvre un dimanche, service fermé", ATTENTE),
]  # fmt: skip
# prints made by demo.social, on vouchers of BONS by their order in it
IMPRESSIONS = {0: 1, 1: 2, 2: 1, 4: 1}
# the voucher used, some days after its issue, and the one cancelled
UTILISE, ANNULE = (1, 2), (3, "Analyses finalement faites sans bon, payées par l'agent")
MOTIF_REJET = "Le motif ne dit pas pourquoi ces soins ne pouvaient pas attendre."


class Command(BaseCommand):
    help = (
        "Charge des bons de soins fictifs, pour la démonstration. Demande create_demo_users et "
        "create_demo_agents. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Bons de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        users = get_user_model().objects.in_bulk(USERS, field_name="username")
        if len(users) != len(USERS) or self.agent("0001") is None:
            raise CommandError("Lancez d'abord create_demo_users et create_demo_agents.")
        call_command("create_demo_prestataires", stdout=self.stdout)
        crees = 0
        if not BonDeSoins.objects.exists():
            with transaction.atomic():
                self.poster()
                auteur, chef = get_user_model().objects.filter(username__in=USERS).order_by(
                    "-username"
                )  # fmt: skip
                crees = sum(self.emettre(auteur, i, *ligne) for i, ligne in enumerate(BONS))
                crees += sum(self.urgence(auteur, chef, *ligne) for ligne in URGENCES)
        self.stdout.write(self.style.SUCCESS(f"Bons de soins de démonstration : {crees} créés."))

    @staticmethod
    def agent(numero: str) -> Agent | None:
        return Agent.objects.filter(matricule__contains=f"/{numero}/").first()

    def poster(self) -> None:
        """The Service Social's two agents, hired this month so that no earlier pay changes."""
        debut = timezone.localdate().replace(day=1)
        for compte, (nom, postnom, prenom), sexe, naissance, fonction, grade in SERVICE:
            matricule = COMPTES_AGENTS[compte]
            if Agent.objects.filter(matricule=matricule).exists():
                continue
            agent = Agent.objects.create(
                matricule=matricule, nom=nom, postnom=postnom, prenom=prenom, sexe=sexe,
                date_naissance=naissance, lieu_naissance="Kinshasa",
            )  # fmt: skip
            Contrat.objects.create(
                agent=agent, date_debut=debut,
                type_contrat=TypeContrat.objects.ouvertes(debut).get(code="CDI"),
            )  # fmt: skip
            Affectation.objects.create(
                agent=agent, date_effet=debut,
                unite=UniteOrganisationnelle.objects.ouvertes(debut).get(code="DRH-SOC"),
                fonction=Fonction.objects.ouvertes(debut).get(code=fonction),
            )  # fmt: skip
            Classement.objects.create(
                agent=agent, date_effet=debut,
                echelon=Echelon.objects.ouvertes(debut).get(grade__code=grade, numero=1),
            )  # fmt: skip
            self.stdout.write(f"créé  {agent}")
        lier_comptes_demo()

    def qui(self, jour, numero, prenom, code, soin) -> dict | None:
        """Who, where and for what, or None when the day's records refuse it."""
        agent = bons.charger(self.agent(numero).pk)
        dependant = next(
            (d for d in (*agent.conjoints.all(), *agent.enfants.all()) if d.prenom == prenom), None
        )
        prestataire = Prestataire.objects.get(code=code)
        if (prenom and dependant is None) or bons.refus(agent, dependant, prestataire, jour):
            self.stdout.write(f"passé  bon du {jour:%d/%m/%Y} pour {prenom or agent}")
            return None
        return {"agent": agent, "dependant": dependant, "prestataire": prestataire,
                "type_soin": TypeSoin.objects.get(nom=soin)}  # fmt: skip

    def emettre(self, auteur, i, jours, *ligne) -> int:
        jour = timezone.localdate() + timedelta(days=jours)
        qui = self.qui(jour, *ligne)
        if qui:
            bon = bons.emettre(auteur=auteur, jour=jour, **qui)
            for _ in range(IMPRESSIONS.get(i, 0)):
                bons.imprimer(bon, auteur)
            if i == UTILISE[0]:
                bons.utiliser(bon, jour + timedelta(days=UTILISE[1]), auteur)
            if i == ANNULE[0]:
                bons.annuler(bon, ANNULE[1], auteur)
        return int(bool(qui))

    def urgence(self, auteur, chef, jours, *ligne) -> int:
        *ligne, motif, sort = ligne
        jour = timezone.localdate() + timedelta(days=jours)
        qui = self.qui(jour, *ligne)
        if qui is None:
            return 0
        bon = bons.saisir_urgence(auteur, jour, motif, **qui)
        if sort == VALIDE:
            services.valider(bon.operation, chef)
        elif sort == REJETE:
            services.rejeter(bon.operation, chef, MOTIF_REJET)
        return 1
