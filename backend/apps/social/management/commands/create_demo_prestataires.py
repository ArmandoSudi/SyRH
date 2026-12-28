from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.social.models import Convention, Prestataire

# code, type, name, address, town, contact, phone, email. Fictional providers, for development
# only: the ARPTC's real list is Q13.
PRESTATAIRES = [
    ("HDF", "hopital", "Hôpital du Fleuve", "12, avenue du Port, Gombe", "Kinshasa",
     "Service des conventions", "+243 81 000 0101", "conventions@hopital-fleuve.example"),
    ("CMB", "hopital", "Centre médical des Baobabs", "45, avenue des Baobabs, Ngaliema",
     "Kinshasa", "Accueil des entreprises", "+243 81 000 0102", "accueil@baobabs.example"),
    ("HSM", "hopital", "Hôpital Saint-Martin", "3, avenue de la Gare", "Matadi",
     "", "+243 81 000 0103", ""),
    ("PHP", "pharmacie", "Pharmacie du Port", "8, avenue du Commerce, Gombe", "Kinshasa",
     "", "+243 81 000 0104", "commandes@pharmacie-port.example"),
    ("PHS", "pharmacie", "Pharmacie du Soleil", "", "Lubumbashi", "", "", ""),
    ("LAB", "laboratoire", "Laboratoire Analyses Plus", "27, avenue de la Science, Gombe",
     "Kinshasa", "Secrétariat", "+243 81 000 0105", "resultats@analyses-plus.example"),
    ("LBK", "laboratoire", "Laboratoire biologique du Kasaï", "", "Kananga", "", "", ""),
    ("OPC", "optique", "Optique Claire", "5, avenue des Écoles, Lingwala", "Kinshasa",
     "", "+243 81 000 0106", ""),
]  # fmt: skip


def conventions(annee: int) -> dict[str, list[tuple[str, date, date | None]]]:
    """The agreements by provider, around the current year, so that the four states show on any
    day: in force, to come, ended, none (PHS)."""

    def an(a: int) -> tuple[date, date]:
        return date(a, 1, 1), date(a, 12, 31)

    return {
        # Renewed once.
        "HDF": [(f"CONV/{annee - 1}/001", *an(annee - 1)), (f"CONV/{annee}/001", *an(annee))],
        "CMB": [(f"CONV/{annee - 2}/004", date(annee - 2, 7, 1), None)],
        "HSM": [(f"CONV/{annee - 1}/009", *an(annee - 1))],
        "PHP": [(f"CONV/{annee}/002", *an(annee))],
        "LAB": [("", date(annee - 1, 3, 1), None)],  # no number
        "LBK": [(f"CONV/{annee + 1}/001", *an(annee + 1))],
        "OPC": [(f"CONV/{annee}/003", *an(annee))],
    }


class Command(BaseCommand):
    help = (
        "Charge des hôpitaux et prestataires fictifs, pour la démonstration. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Prestataires de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )

        crees = 0
        par_code = conventions(timezone.localdate().year)
        with transaction.atomic():
            for code, type_, nom, adresse, ville, contact, telephone, courriel in PRESTATAIRES:
                prestataire, nouveau = Prestataire.objects.get_or_create(
                    code=code,
                    defaults={
                        "type": type_,
                        "nom": nom,
                        "adresse": adresse,
                        "ville": ville,
                        "contact": contact,
                        "telephone": telephone,
                        "courriel": courriel,
                    },
                )
                if not nouveau:
                    continue
                crees += 1
                self.stdout.write(f"créé  {prestataire}")
                for numero, debut, fin in par_code.get(code, ()):
                    Convention.objects.create(
                        prestataire=prestataire, numero=numero, date_debut=debut, date_fin=fin
                    )

        fait = f"Prestataires de démonstration prêts : {crees} créés."
        self.stdout.write(self.style.SUCCESS(fait))
