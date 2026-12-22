"""Demo parallel run (parallel run plan 4.1): the two months before this one, closed with the
official figures imported and the differences explained, but one in the last month, so that the
switch waits for it; this month in progress, its figures to import with the file of
ecrire_paie_officielle_demo.

Its months are paid by the official payroll: it replaces create_demo_periodes and the commands that
follow it (virements, prets, decomptes, envois), and refuses to run after them. Refuses to run when
DEBUG is off; does nothing once a run exists, so running it twice changes nothing."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.paie import double_comparaison, double_paie, periodes
from apps.paie.double_demo import paie_officielle
from apps.paie.models import CauseDouble, DoublePaie, PeriodePaie, RoleRubrique
from apps.validations import services

COMPTES = ("demo.remuneration", "demo.chef-remuneration", "demo.direction")
EXPLICATIONS = {
    RoleRubrique.CNSS: (
        CauseDouble.ARRONDI,
        "La paie officielle arrondit la CNSS au centime supérieur.",
    ),
    RoleRubrique.ANCIENNETE: (
        CauseDouble.REGLE,
        "La paie officielle calcule la prime d'ancienneté sur l'ancien barème.",
    ),
}


class Command(BaseCommand):
    help = (
        "Charge une double paie de démonstration, à la place de create_demo_periodes et des "
        "commandes qui le suivent. Développement uniquement : refuse de s'exécuter quand DEBUG est "
        "désactivé. Demande create_demo_users et create_demo_agents."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Double paie de démonstration refusée : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        if DoublePaie.objects.exists():
            self.stdout.write(self.style.SUCCESS("Double paie de démonstration : déjà chargée."))
            return
        if PeriodePaie.objects.exists():
            raise CommandError(
                "Des mois de paie existent déjà, payés par SyRH : chargez la double paie dans une "
                "base sans create_demo_periodes."
            )
        comptes = (
            get_user_model()
            .objects.filter(agent__isnull=False)
            .in_bulk(COMPTES, field_name="username")
        )
        if len(comptes) != len(COMPTES):
            raise CommandError("Lancez d'abord create_demo_users puis create_demo_agents.")
        self.auteur, self.chef, self.directeur = (comptes[nom] for nom in COMPTES)
        for commande in ("baremes", "calcul", "releves", "en_tete"):
            call_command(f"create_demo_{commande}", stdout=self.stdout)

        mois = timezone.localdate().replace(day=1)
        precedent = (mois - timedelta(days=1)).replace(day=1)
        avant = (precedent - timedelta(days=1)).replace(day=1)
        with transaction.atomic():
            periode = self.ouvrir(avant)
            double_paie.demarrer(avant, self.auteur)
            self.clore(periode, absent=False)
            self.clore(self.ouvrir(precedent), absent=True)
            self.ouvrir(mois)
        self.stdout.write(
            self.style.SUCCESS("Double paie de démonstration : 3 mois, 2 paies officielles.")
        )

    def ouvrir(self, mois) -> PeriodePaie:
        return periodes.demarrer(periodes.ouvrir(mois, self.auteur), self.auteur)

    def clore(self, periode: PeriodePaie, absent: bool) -> None:
        operation = services.valider(periodes.soumettre(periode, self.auteur).operation, self.chef)
        if operation.statut == services.S.A_APPROUVER:  # unless its rule is off
            services.valider(operation, self.directeur)
        periode = PeriodePaie.objects.get(pk=periode.pk)
        double_paie.importer(periode, paie_officielle(periode, absent), self.auteur)
        for poste, (cause, motif) in EXPLICATIONS.items():
            agents = [
                ligne["agent"]
                for ligne in double_comparaison.comparer(periode)["agents"]
                if any(e["poste"] == poste for e in ligne["ecarts"])
            ]
            double_comparaison.expliquer(periode, poste, agents, cause, motif, self.auteur)
