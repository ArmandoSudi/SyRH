"""Demo absences (absences, group 5): one of each status, on agents in service.

demo.personnel enters them, with their pieces, and submits them; demo.chef-personnel
validates or rejects. Dates are relative to today, so the list always has past, current
and coming absences. Runs once: nothing is added when absences exist.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents import absences
from apps.agents.documents import create_document
from apps.agents.models import Absence, Agent
from apps.referentiels.management.commands.create_demo_sorties import OUVERTURE
from apps.referentiels.models import TypeAbsence, TypeDocument
from apps.validations import services

from .create_demo_agents import demo_file

AUTEUR = "demo.personnel"
VALIDEUR = "demo.chef-personnel"

# matricule, type code, first and last day (days from today), reason, what happens:
# validee, soumise, brouillon, rejetee (with its reason), annulee (with its reason) or
# raccourcie (with the actual last day).
ABSENCES_DEMO = [
    ("ARPTC/0003/2010", "CA", -60, -46, "Congé annuel 2026, première partie", ("validee",)),
    ("ARPTC/0006/2014", "MAL", -30, -21, "Paludisme", ("validee",)),
    ("ARPTC/0011/2022", "MIS", 5, 9, "Contrôle des opérateurs à Goma", ("soumise",)),
    ("ARPTC/0002/2008", "CC", 14, 16, "Mariage d'un enfant", ("brouillon",)),
    ("ARPTC/0013/2019", "AUT", -10, -10, "Démarche administrative",
     ("rejetee", "Joindre la convocation et préciser l'heure de retour.")),
    ("ARPTC/0014/2021", "CA", -90, -80, "Congé annuel",
     ("annulee", "Congé reporté à la demande du service.")),
    ("ARPTC/0003/2010", "MAL", -20, -11, "Fracture du poignet", ("raccourcie", -15)),
]  # fmt: skip


class Command(BaseCommand):
    help = (
        "Charge des absences fictives, une par statut, pour la démonstration. "
        "Exécute d'abord create_demo_agents ; les comptes demo.personnel et "
        "demo.chef-personnel doivent exister (create_demo_users). "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Absences de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_agents", stdout=self.stdout)
        User = get_user_model()
        auteur = User.objects.filter(username=AUTEUR, agent__isnull=False).first()
        valideur = User.objects.filter(username=VALIDEUR, agent__isnull=False).first()
        if auteur is None or valideur is None:
            raise CommandError(
                f"Les comptes {AUTEUR} et {VALIDEUR} manquent : exécutez create_demo_users."
            )
        self.ouvrir_types()
        created = 0
        if not Absence.objects.exists():
            with transaction.atomic():
                for entree in ABSENCES_DEMO:
                    created += self.absence(auteur, valideur, *entree)
        self.stdout.write(
            self.style.SUCCESS(f"Absences de démonstration prêtes : {created} créées.")
        )

    def ouvrir_types(self) -> None:
        """The seeded types open on the day of their migration (absence types D8): the demo
        opens the unused ones from OUVERTURE, like its other reference data, so absences
        before that day can be shown."""
        for row in TypeAbsence.objects.filter(date_ouverture__gt=OUVERTURE, absences__isnull=True,
                                              date_fermeture__isnull=True):  # fmt: skip
            piece = row.type_document
            if piece is not None and piece.date_ouverture > OUVERTURE:
                continue
            row.date_ouverture = OUVERTURE
            row.full_clean()
            row.save()
            self.stdout.write(f"ouvert depuis {OUVERTURE:%d/%m/%Y}  {row}")

    def absence(self, auteur, valideur, matricule, code, debut, fin, motif, suite) -> int:
        today = timezone.localdate()
        agent = Agent.objects.get(matricule=matricule)
        debut, fin = today + timedelta(days=debut), today + timedelta(days=fin)
        type_absence = TypeAbsence.objects.ouvertes(debut).get(code=code)
        documents = []
        if type_absence.type_document_id:
            documents.append(self.piece(agent, type_absence, debut).pk)
        row = absences.enregistrer(agent, {"type": type_absence, "date_debut": debut,
                                           "date_fin": fin, "motif": motif},
                                   documents, auteur)  # fmt: skip
        statut, *detail = suite
        if row.operation_id and statut != "brouillon":
            operation = services.soumettre(row.operation, auteur)
            if statut == "rejetee":
                services.rejeter(operation, valideur, detail[0])
            elif statut != "soumise":
                services.valider(operation, valideur)
        if statut == "annulee":
            absences.annuler(row, detail[0], auteur)
        elif statut == "raccourcie":
            absences.raccourcir(row, today + timedelta(days=detail[0]), auteur)
        row.refresh_from_db()
        self.stdout.write(f"créé  {row} ({row.statut})")
        return 1

    def piece(self, agent, type_absence, jour):
        type_document = TypeDocument.objects.get(pk=type_absence.type_document_id)
        nom = f"{type_document.nom} {agent.nom} {jour:%Y-%m-%d}.pdf"
        recipe = ("pdf", type_document.nom, f"{agent.prenom} {agent.nom}".strip(),
                  f"Du {jour:%d/%m/%Y}")  # fmt: skip
        upload = ContentFile(demo_file(recipe), name=nom)
        document = create_document(agent, type_document, upload, date_document=jour)
        self.stdout.write(f"créé  {document}")
        return document
