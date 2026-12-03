from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.referentiels.models import TypeDistinction, TypeDocument, TypeSanction

from .create_demo_sorties import OUVERTURE

# code, name, deduction, dated. Sanctions and distinctions D3; the ARPTC's list is to come.
SANCTIONS = [
    ("AVT", "Avertissement", False, False),
    ("BLA", "Blâme", False, False),
    ("RET", "Retenue sur traitement", True, False),
    ("MAP", "Mise à pied", True, True),
]

# code, name, with an amount.
DISTINCTIONS = [
    ("FEL", "Lettre de félicitations", False),
    ("PRX", "Prime exceptionnelle", True),
    ("MED", "Médaille du mérite", False),
]


class Command(BaseCommand):
    help = (
        "Charge des types de sanction et de distinction, pour la démonstration. "
        "Exécute d'abord create_demo_pieces. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Types de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )

        call_command("create_demo_pieces", stdout=self.stdout)
        created = 0
        with transaction.atomic():
            decision = TypeDocument.objects.get(code="DEC", date_ouverture=OUVERTURE)
            for code, nom, retenue, datee in SANCTIONS:
                row, new = TypeSanction.objects.get_or_create(
                    code=code, date_ouverture=OUVERTURE,
                    defaults={"nom": nom, "type_document": decision, "retenue": retenue,
                              "datee": datee},
                )  # fmt: skip
                created += self.report(row, new)
            for code, nom, montant in DISTINCTIONS:
                row, new = TypeDistinction.objects.get_or_create(
                    code=code, date_ouverture=OUVERTURE,
                    defaults={"nom": nom, "type_document": decision, "montant": montant},
                )  # fmt: skip
                created += self.report(row, new)

        done = f"Types de sanction et de distinction prêts : {created} créés."
        self.stdout.write(self.style.SUCCESS(done))

    def report(self, obj, new: bool) -> int:
        if new:
            self.stdout.write(f"créé  {obj}")
        return int(new)
