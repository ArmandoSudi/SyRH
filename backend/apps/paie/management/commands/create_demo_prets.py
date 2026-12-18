"""Demo loans and advances (advances and loans plan 4.1): for the month in progress, a loan with an
advance, a suspended loan, an advance larger than the pay, then one to validate and one rejected.
Then a bank's loan after a change of bank (bank loan deductions plan 4.1); create_demo_decomptes
adds one after a death. Needs create_demo_periodes. Refuses to run when DEBUG is off; does nothing
once loans exist, the ARPTC's and the banks' apart, so running it twice changes nothing."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.agents.management.commands.create_demo_agents import demo_file
from apps.agents.models import Agent, ferme_le
from apps.paie import prets
from apps.paie.models import CausePret, GenreChangement, NaturePret, PeriodePaie, Pret
from apps.referentiels.models import Banque
from apps.validations import services

USERS = ("demo.remuneration", "demo.chef-remuneration")
VALIDE, SUSPENDU, ATTENTE, REJETE = "validé", "suspendu", "attente", "rejeté"
PRET, AVANCE = NaturePret.PRET, NaturePret.AVANCE
# number in the matricule, kind, amount, months, reason, what becomes of it
PRETS = [
    ("0013", PRET, 1500, 10, "Prêt scolaire, décision DEC/DG/2026/188", VALIDE),
    ("0013", AVANCE, 200, 1, "Avance de décembre, demande du 10/12/2026", VALIDE),
    ("0015", PRET, 2400, 12, "Prêt logement, décision DEC/DG/2026/191", SUSPENDU),
    ("0016", AVANCE, 900, 1, "Avance pour frais médicaux, demande du 08/12/2026", VALIDE),
    ("0023", PRET, 600, 6, "Prêt social, décision DEC/DG/2026/202", ATTENTE),
    ("0004", PRET, 5000, 5, "Prêt véhicule", REJETE),
]
# A bank's loan after a change of bank: matricule, lending banks by preference (the first one that
# does not pay the agent), amount, months, the bank's reference, reason.
BANCAIRE = ("ARPTC/0017/2016", ("BIK", "CEQ"), 1200, 12, "PR/2024/0917",
            "Courrier de la banque du 02/12/2026 : l'agent n'est plus payé chez elle")  # fmt: skip
MOTIF_SUSPENSION = "Frais de scolarité de décembre, accord du chef de service"
MOTIF_REJET = "La décision du Directeur général manque."


class Command(BaseCommand):
    help = (
        "Charge des prêts et des avances de démonstration. Demande create_demo_periodes. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Prêts de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        users = get_user_model().objects.filter(agent__isnull=False).in_bulk(
            USERS, field_name="username"
        )  # fmt: skip
        if len(users) != len(USERS) or not PeriodePaie.objects.exists():
            raise CommandError(
                "Lancez d'abord create_demo_users, create_demo_agents et create_demo_periodes."
            )
        crees = 0
        auteur, chef = (users[nom] for nom in USERS)
        if not Pret.objects.exclude(nature=NaturePret.BANCAIRE).exists():
            with transaction.atomic():
                crees = sum(self.saisir(auteur, chef, *ligne) for ligne in PRETS)
        if not Pret.objects.filter(nature=NaturePret.BANCAIRE).exists():
            with transaction.atomic():
                crees += preter_banque(auteur, chef, *BANCAIRE, CausePret.CHANGEMENT_BANQUE)
        self.stdout.write(self.style.SUCCESS(f"Prêts et avances de démonstration : {crees} créés."))

    @staticmethod
    def saisir(auteur, chef, numero, nature, montant, nombre_mois, motif, sort) -> int:
        agent = Agent.objects.filter(matricule__contains=f"/{numero}/").first()
        if agent is None:
            return 0
        mois = prets.prochain_mois()
        valeurs = {
            "nature": nature,
            "montant": montant,
            "premier_mois": mois,
            "nombre_mois": nombre_mois,
            "motif": motif,
        }
        pret = prets.saisir(agent, valeurs, auteur)
        if sort == REJETE:
            services.rejeter(pret.operation, chef, MOTIF_REJET)
        elif sort != ATTENTE:
            services.valider(pret.operation, chef)
        if sort == SUSPENDU:
            pret = Pret.objects.get(pk=pret.pk)
            suspension = {
                "genre": GenreChangement.SUSPENSION,
                "premier_mois": mois,
                "nombre_mois": 1,
                "motif": MOTIF_SUSPENSION,
            }
            services.valider(prets.changer(pret, suspension, auteur).operation, chef)
        return 1


def courrier(banque: Banque, reference: str) -> ContentFile:
    lignes = (f"Courrier de {banque.nom}", f"Prêt {reference} : reste dû à retenir sur la paie")
    nom = f"Courrier {banque.code} {reference.replace('/', '-')}.pdf"
    return ContentFile(demo_file(("pdf", *lignes)), name=nom)


def preter_banque(auteur, chef, matricule, codes, montant, nombre_mois, reference, motif, cause):
    """A bank's loan with its letter, validated. Nothing when the agent or a bank is missing."""
    agent = Agent.objects.filter(matricule=matricule).first()
    if agent is None:
        return 0
    paye_par = (
        agent.comptes_bancaires.filter(retire=False)
        .order_by("-date_effet")
        .values_list("banque__code", flat=True)
        .first()
    )
    jour = prets.prochain_mois()
    ouvertes = {b.code: b for b in Banque.objects.filter(code__in=codes) if not ferme_le(b, jour)}
    banque = next((ouvertes[c] for c in codes if c != paye_par and c in ouvertes), None)
    if banque is None:
        return 0
    valeurs = {
        "nature": NaturePret.BANCAIRE,
        "montant": montant,
        "premier_mois": prets.prochain_mois(),
        "nombre_mois": nombre_mois,
        "motif": motif,
        "banque": banque,
        "cause": cause,
        "reference": reference,
        "courrier": courrier(banque, reference),
    }
    pret = prets.saisir(agent, valeurs, auteur)
    services.valider(pret.operation, chef)
    return 1
