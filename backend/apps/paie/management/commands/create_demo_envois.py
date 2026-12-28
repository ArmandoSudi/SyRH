"""Demo mail settings and payslips by email (payslips by email plan 4.1): « Messagerie » points to
the local test server of `serveur_smtp_essai`, and the latest closed month is sent through it,
one address refused, the agents without one left « sans adresse ». Needs create_demo_periodes.
Refuses to run when DEBUG is off; does nothing once settings or a sending exist, so running it
twice changes nothing."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.agents.models import Coordonnees
from apps.core import messagerie
from apps.core.models import ParametresMessagerie, Securite
from apps.core.smtp_essai import DEMO_MOT_DE_PASSE, DEMO_PORT, DEMO_UTILISATEUR, ServeurEssai
from apps.paie import envois
from apps.paie.models import EtatPeriode, LotEnvoi, PeriodePaie

USERS = ("demo.admin", "demo.remuneration")


class Command(BaseCommand):
    help = (
        "Charge des paramètres de messagerie et un envoi des bulletins par courriel de "
        "démonstration. Demande create_demo_periodes. Développement uniquement : refuse de "
        "s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Envois de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        users = get_user_model().objects.in_bulk(USERS, field_name="username")
        if len(users) != len(USERS):
            raise CommandError("Lancez d'abord create_demo_users.")
        admin, auteur = (users[nom] for nom in USERS)
        crees = 0
        if not ParametresMessagerie.objects.exists():
            ParametresMessagerie.objects.create(
                pk=1,
                hote="127.0.0.1",
                port=DEMO_PORT,
                securite=Securite.AUCUNE,
                utilisateur=DEMO_UTILISATEUR,
                mot_de_passe_chiffre=messagerie.chiffrer(DEMO_MOT_DE_PASSE),
                expediteur_adresse="paie@arptc.example",
                expediteur_nom="ARPTC — Rémunération",
                cree_par=admin,
                modifie_par=admin,
            )
            crees = 1
        resultat = self.envoyer(auteur)
        self.stdout.write(
            self.style.SUCCESS(
                f"Envois de démonstration : {crees} paramètres de messagerie, {resultat}."
            )
        )

    def envoyer(self, auteur) -> str:
        periodes = PeriodePaie.objects.prefetch_related("clotures__operation").order_by("-mois")
        periode = next((p for p in periodes if p.etat == EtatPeriode.CLOTUREE), None)
        if periode is None or LotEnvoi.objects.filter(periode=periode).exists():
            return "aucun envoi"
        bulletins = periode.cloture.bulletins.order_by("unite_nom", "nom", "matricule")
        adresses = dict(
            Coordonnees.objects.filter(agent__in=bulletins.values("agent"))
            .exclude(courriel="")
            .values_list("agent_id", "courriel")
        )
        # The first address of the month is refused, to show a failure and its resend.
        refusee = next((adresses[b.agent_id] for b in bulletins if b.agent_id in adresses), None)
        try:
            serveur = ServeurEssai(
                DEMO_UTILISATEUR, DEMO_MOT_DE_PASSE, [refusee] if refusee else [], DEMO_PORT
            )
        except OSError:
            return f"aucun envoi (le port {DEMO_PORT} est occupé : arrêtez serveur_smtp_essai)"
        with serveur:
            lot = LotEnvoi.objects.create(periode=periode, cree_par=auteur, modifie_par=auteur)
            envois.executer(lot.pk)
        lot.refresh_from_db()
        return (
            f"{lot.envoyes} bulletins envoyés, {lot.echecs} échec, {lot.sans_adresse} sans adresse"
        )
