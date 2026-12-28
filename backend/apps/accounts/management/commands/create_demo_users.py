from getpass import getpass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.roles import EXTRA_PERMISSIONS, GROUPS, sync_groups

# Demo accounts beyond one per profile: the chef de bureau of the validation circuit has
# no profile of its own (validation workflow).
EXTRA_DEMO = {"chef-bureau-carriere": ("Gestion de carrière", "Chef de bureau — Carrière")}

# The demo accounts' agents (validation workflow D2): the attaché and chef of the bureau
# Gestion des carrières, the chef of its service and the directeur of the DRH
# (create_demo_agents).
COMPTES_AGENTS = {
    "demo.carriere": "ARPTC/0014/2021",
    "demo.chef-bureau-carriere": "ARPTC/0013/2019",
    "demo.chef-carriere": "ARPTC/0002/2008",
    "demo.direction": "ARPTC/0001/2008",
    # Service Administration du personnel (wife): an assistant and the chef de service.
    "demo.personnel": "ARPTC/0007/2015",
    "demo.chef-personnel": "ARPTC/0015/2017",
    # Service Rémunération (pay period): an accountant of its bureau and the chef de service.
    "demo.remuneration": "ARPTC/0011/2022",
    "demo.chef-remuneration": "ARPTC/0017/2016",
    # Service Social (care vouchers): an assistant and the chef de service (create_demo_bons).
    "demo.social": "ARPTC/0025/2026",
    "demo.chef-social": "ARPTC/0026/2026",
    # Service Formation (training sessions): the same (create_demo_sessions).
    "demo.formation": "ARPTC/0027/2026",
    "demo.chef-formation": "ARPTC/0028/2026",
}


def lier_comptes_demo() -> int:
    """Link the demo accounts to their agents, when both exist; returns how many changed."""
    from apps.agents.models import Agent

    User = get_user_model()
    changed = 0
    for username, matricule in COMPTES_AGENTS.items():
        user = User.objects.filter(username=username).first()
        agent = Agent.objects.filter(matricule=matricule).first()
        if user is None or agent is None or user.agent_id == agent.pk:
            continue
        User.objects.filter(agent=agent).exclude(pk=user.pk).update(agent=None)
        user.agent = agent
        user.save(update_fields=["agent"])
        changed += 1
    return changed


class Command(BaseCommand):
    help = (
        "Crée ou met à jour un compte de démonstration par profil (demo.<profil>). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--password", help="Mot de passe commun aux comptes ; demandé s'il est absent."
        )

    def handle(self, *args, password=None, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Comptes de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        if not password:
            password = getpass("Mot de passe des comptes de démonstration : ")
            if password != getpass("Confirmez le mot de passe : "):
                raise CommandError("Les deux mots de passe ne correspondent pas.")
        if not password:
            raise CommandError("Le mot de passe ne peut pas être vide.")

        User = get_user_model()
        with transaction.atomic():
            sync_groups()
            comptes = [(name, slug, name) for name, (slug, _) in GROUPS.items()]
            comptes += [(name, slug, label) for slug, (name, label) in EXTRA_DEMO.items()]
            for name, slug, label in comptes:
                user, created = User.objects.get_or_create(username=f"demo.{slug}")
                user.first_name = "Démo"
                user.last_name = label
                # The reserved .example domain: the daily digest shows in the worker's console
                # output and could never reach a real mailbox (notifications plan 7.1).
                user.email = f"{slug}@syrh.example"
                user.is_active = True
                # Profiles that work in Django admin (roles D9, organisation D17).
                user.is_staff = name in EXTRA_PERMISSIONS
                user.is_superuser = False
                user.set_password(password)
                user.save()
                user.groups.set([Group.objects.get(name=name)])
                verb = "créé" if created else "mis à jour"
                self.stdout.write(f"{user.username:<26} {verb:<12} {label}")
            lier_comptes_demo()

        self.stdout.write(self.style.SUCCESS(f"{len(comptes)} comptes de démonstration prêts."))
