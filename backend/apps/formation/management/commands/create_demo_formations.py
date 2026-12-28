"""A fictional catalogue and its organisations (training catalogue D1, D3; the
real ones are Q74)."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.formation.models import Formation, Organisme

# title, field, skills, hours, still in the catalogue
FORMATIONS = [
    ("Accueil des nouveaux agents", "Vie professionnelle",
     "Connaître l'ARPTC, ses services et ses règles", 7, True),
    ("Anglais professionnel", "Langues", "Conduire une réunion et écrire un courrier en anglais",
     60, True),
    ("Excel avancé", "Informatique", "Construire un tableau croisé et un graphique", 21, True),
    ("Gestion du spectre des fréquences", "Régulation des télécommunications",
     "Planifier et coordonner des bandes de fréquences", 80, True),
    ("Passation des marchés publics", "Finances et marchés",
     "Préparer un dossier d'appel d'offres", 40, True),
    ("Sécurité des systèmes d'information", "Informatique",
     "Analyser un risque et choisir une mesure de protection", 35, True),
    ("Bureautique sous Windows XP", "Informatique", "", 14, False),
]  # fmt: skip
# name, type, town, country, contact, phone, email
ORGANISMES = [
    ("ARPTC, formateurs internes", "interne", "Kinshasa", "RD Congo", "Service Formation", "", ""),
    ("Institut du Fleuve", "public", "Kinshasa", "RD Congo", "Secrétariat académique",
     "+243 81 000 0201", "formation@institut-fleuve.example"),
    ("Cabinet Savoirs Plus", "prive", "Lubumbashi", "RD Congo", "", "+243 81 000 0202",
     "contact@savoirs-plus.example"),
    ("Académie internationale des télécoms", "international", "Genève", "Suisse",
     "Bureau des inscriptions", "", "inscriptions@academie-telecoms.example"),
]  # fmt: skip


class Command(BaseCommand):
    help = (
        "Charge un catalogue de formations et des organismes fictifs, pour la démonstration. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Formations de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        crees = 0
        with transaction.atomic():
            for intitule, domaine, competences, heures, actif in FORMATIONS:
                if not Formation.objects.filter(intitule=intitule).exists():
                    Formation.objects.create(
                        intitule=intitule, domaine=domaine, competences=competences,
                        duree_heures=heures, actif=actif,
                    )  # fmt: skip
                    crees += 1
            for nom, type_, ville, pays, contact, telephone, courriel in ORGANISMES:
                if not Organisme.objects.filter(nom=nom).exists():
                    Organisme.objects.create(
                        nom=nom, type=type_, ville=ville, pays=pays, contact=contact,
                        telephone=telephone, courriel=courriel,
                    )  # fmt: skip
                    crees += 1
        self.stdout.write(self.style.SUCCESS(f"Formations de démonstration : {crees} créées."))
