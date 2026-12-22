"""A local SMTP server that receives SyRH's emails, for the demo and for trying « Messagerie »
(payslips by email, validation 7). Each email is written as an .eml file and named on the
screen; nothing leaves the machine. Development only."""

import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core.smtp_essai import DEMO_MOT_DE_PASSE, DEMO_PORT, DEMO_UTILISATEUR, ServeurEssai


class Command(BaseCommand):
    help = (
        "Démarre un serveur de messagerie d'essai sur cette machine : il reçoit les messages de "
        "SyRH et les enregistre en fichiers .eml, sans rien envoyer. Développement uniquement."
    )

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=DEMO_PORT)
        parser.add_argument("--utilisateur", default=DEMO_UTILISATEUR)
        parser.add_argument("--mot-de-passe", default=DEMO_MOT_DE_PASSE)
        parser.add_argument(
            "--refuser", action="append", default=[], help="Une adresse à refuser (répétable)."
        )
        parser.add_argument("--dossier", default="courriels-essai")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Serveur d'essai refusé : DEBUG est désactivé.")
        dossier = Path(options["dossier"]).resolve()
        dossier.mkdir(parents=True, exist_ok=True)
        serveur = ServeurEssai(
            options["utilisateur"], options["mot_de_passe"], options["refuser"], options["port"]
        )
        serveur.demarrer()
        self.stdout.write(
            f"Serveur d'essai sur 127.0.0.1:{serveur.port}, sécurité « Aucune », compte "
            f"« {options['utilisateur']} ». Messages dans {dossier}. Ctrl-C pour arrêter."
        )
        self.stdout.flush()
        vus = 0
        try:
            while True:
                time.sleep(0.5)
                for recu in serveur.recus[vus:]:
                    vus += 1
                    fichier = dossier / f"{vus:05d}.eml"
                    fichier.write_bytes(recu.donnees)
                    m = recu.message
                    self.stdout.write(
                        f"{fichier.name} : {', '.join(recu.destinataires)} — {m['Subject']}"
                    )
                    self.stdout.flush()
        except KeyboardInterrupt:
            pass
        finally:
            serveur.arreter()
