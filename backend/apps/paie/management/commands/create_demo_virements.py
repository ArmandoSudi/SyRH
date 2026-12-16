"""Demo bank transfers (bank transfer plan 4.1): accounts validated, waiting for their validation,
rejected and missing, then the transfer order of the oldest closed month, with one transfer sent
back by the bank. The other closed month is left to pay by hand. Needs create_demo_periodes. Refuses
to run when DEBUG is off; does nothing once an order exists, so running it twice changes nothing."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents import comptes
from apps.agents.models import Agent
from apps.paie import virements
from apps.paie.models import LigneVirement, OrdreVirement, PeriodePaie
from apps.referentiels.models import Banque
from apps.validations import services

USERS = ("demo.remuneration", "demo.chef-remuneration")
VALIDE, ATTENTE, REJETE = "validé", "attente", "rejeté"
# number in the matricule, bank, account number, what becomes of it. ARPTC/0021/2020 has none.
COMPTES = [
    ("0019", "BIK", "00311 0190001 19", VALIDE),
    ("0020", "TRC", "TC-0200020-41", VALIDE),
    ("0022", "BCF", "05100 0220002 37", ATTENTE),
    ("0023", "CEQ", "0700-23-00023", REJETE),
    ("0005", "BIK", "00311 0050005 62", ATTENTE),  # a change: still paid on the former one
]
MOTIF_REJET = "Le numéro ne correspond pas au relevé d'identité bancaire joint."
RETOURNE = "0009"
MOTIF_RETOUR = "Compte clôturé, selon l'avis de la banque."


class Command(BaseCommand):
    help = (
        "Charge des comptes bancaires et un ordre de virement de démonstration. Demande "
        "create_demo_periodes. Développement uniquement : refuse de s'exécuter quand DEBUG est "
        "désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Virements de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        users = get_user_model().objects.filter(agent__isnull=False).in_bulk(
            USERS, field_name="username"
        )  # fmt: skip
        periode = next(
            (
                p
                for p in PeriodePaie.objects.prefetch_related("clotures__operation").order_by(
                    "mois"
                )
                if not virements.empechement(p)
            ),
            None,
        )
        if len(users) != len(USERS) or periode is None:
            raise CommandError(
                "Lancez d'abord create_demo_users, create_demo_agents et create_demo_periodes."
            )
        saisis = ordres = 0
        if not OrdreVirement.objects.exists():
            auteur, chef = (users[nom] for nom in USERS)
            with transaction.atomic():
                saisis = sum(self.saisir(periode, auteur, chef, *ligne) for ligne in COMPTES)
                v = virements.lire(periode.cloture)
                virements.creer(periode, (len(v.a_payer), virements.somme(v.a_payer)), auteur)
                ligne = LigneVirement.objects.filter(matricule__contains=f"/{RETOURNE}/").first()
                if ligne is not None:
                    virements.signaler_retour(ligne, MOTIF_RETOUR, chef)
                ordres = 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Virements de démonstration : {saisis} comptes saisis, {ordres} ordre créé."
            )
        )

    @staticmethod
    def saisir(periode, auteur, chef, agent, banque, numero, sort) -> int:
        agent = Agent.objects.filter(matricule__contains=f"/{agent}/").first()
        if agent is None or comptes.ouverte(agent) is not None:
            return 0
        # A change takes effect now, a first account from the month to pay.
        jour = timezone.localdate() if agent.comptes_bancaires.exists() else periode.mois
        valeurs = {
            "banque": Banque.objects.ouvertes(jour).get(code=banque),
            "numero": numero,
            "date_effet": jour,
        }
        compte = comptes.saisir(agent, valeurs, auteur)
        if sort == VALIDE:
            services.valider(compte.operation, chef)
        elif sort == REJETE:
            services.rejeter(compte.operation, chef, MOTIF_REJET)
        return 1
