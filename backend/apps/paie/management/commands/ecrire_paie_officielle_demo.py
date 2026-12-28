"""Writes a filled template of the official payroll, to try « Paie › Double paie › Importer »
(parallel run plan 4.1). The figures come from SyRH, a few of them changed: development only."""

import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.paie.double_demo import paie_officielle
from apps.paie.models import PeriodePaie


class Command(BaseCommand):
    help = (
        "Écrit le modèle rempli d'une paie officielle fictive, pour essayer l'import. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def add_arguments(self, parser):
        parser.add_argument("mois", help="Le mois, AAAA-MM.")
        parser.add_argument("fichier", help="Le fichier .xlsx à écrire.")
        parser.add_argument(
            "--erreurs", action="store_true", help="Avec deux erreurs : le fichier est refusé."
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Fichier refusé : DEBUG est désactivé.")
        mois = options["mois"]
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mois):
            raise CommandError("Écrivez le mois AAAA-MM.")
        periode = PeriodePaie.objects.filter(mois=date.fromisoformat(f"{mois}-01")).first()
        if periode is None:
            raise CommandError("Ce mois n'est pas ouvert dans « Paie › Périodes ».")
        chemin = Path(options["fichier"])
        chemin.write_bytes(paie_officielle(periode, erreurs=options["erreurs"]))
        self.stdout.write(self.style.SUCCESS(f"Écrit : {chemin}"))
