"""Fictional pay scales for development (pay scales plan 4.1): an amount per demo grade for each
item that takes one, from 1 January 2015, raised on 1 January 2025 with the new grid of
create_demo_classification; and the example IPR brackets of the fixed rules. The real values are
Rémunération's to enter. Refuses to run when DEBUG is off; running it twice changes nothing."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.paie.baremes import dernier_mois_paye, enregistrer
from apps.paie.models import GenreBareme, RubriquePaie
from apps.referentiels.models import Grade

GRILLE_2015 = date(2015, 1, 1)
GRILLE_2025 = date(2025, 1, 1)

# Fictional base salaries in USD, from the lowest grade to the highest open on 1 January 2015.
SALAIRES = [350, 420, 520, 600, 750, 900, 1100, 1500, 2000]
HAUSSE_2025 = Decimal("1.10")

# Each item's amount, as a share of the base salary (fictional).
PARTS = {
    "SAL-BASE": Decimal("1"),
    "LOG": Decimal("0.30"),
    "TRA": Decimal("0.15"),
    "INT": Decimal("0.20"),
    "ANC": Decimal("0.01"),  # per year of seniority
    "SCO": Decimal("0.10"),  # per child, once a year
}

# The example of the fixed rules (0–400 USD: 10 %, 401–800 USD: 12 %), then one more bracket.
TRANCHES_IPR = [("400", "10"), ("800", "12"), (None, "15")]

# Fictional rates of the ARPTC's shares (registers and returns, plan 4.1): the ONEM has none, to
# show what a missing rate gives.
PARTS_ARPTC = {"CNSS-P": "13", "INPP": "3"}


def arrondi(montant: Decimal) -> Decimal:
    """To the nearest 5 USD, at least 5."""
    return max(Decimal(5), (montant / 5).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 5)


def grades_au(jour: date) -> list[Grade]:
    return list(
        Grade.objects.ouvertes(jour).select_related("categorie").order_by("categorie__rang", "rang")
    )


class Command(BaseCommand):
    help = (
        "Charge des barèmes de paie fictifs. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Barèmes de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        grades = {jour: grades_au(jour) for jour in (GRILLE_2015, GRILLE_2025)}
        if len(grades[GRILLE_2015]) != len(SALAIRES):
            raise CommandError(
                "Les grades de démonstration manquent : lancez d'abord create_demo_classification."
            )

        crees = 0
        with transaction.atomic():
            for rubrique in RubriquePaie.objects.ouvertes(date.today()):
                genre = rubrique.genre_bareme
                if genre == GenreBareme.PAR_GRADE and rubrique.code in PARTS:
                    for jour, hausse in ((GRILLE_2015, Decimal(1)), (GRILLE_2025, HAUSSE_2025)):
                        montants = [
                            {
                                "grade": grade.pk,
                                "montant": arrondi(
                                    Decimal(salaire) * hausse * PARTS[rubrique.code]
                                ),
                            }
                            for grade, salaire in zip(grades[jour], SALAIRES, strict=True)
                        ]
                        crees += self.version(rubrique, {"date_effet": jour, "montants": montants})
                elif rubrique.code in PARTS_ARPTC:
                    crees += self.taux(rubrique)
                elif genre == GenreBareme.TRANCHES_IPR:
                    tranches = [{"plafond": p, "taux": t} for p, t in TRANCHES_IPR]
                    crees += self.version(
                        rubrique, {"date_effet": GRILLE_2015, "tranches": tranches}
                    )
        self.stdout.write(self.style.SUCCESS(f"Barèmes de démonstration : {crees} créés."))

    def taux(self, rubrique: RubriquePaie) -> int:
        """None when a month is closed already: its rates are locked."""
        if dernier_mois_paye() is not None:
            return 0
        taux = PARTS_ARPTC[rubrique.code]
        return self.version(rubrique, {"date_effet": GRILLE_2015, "taux": taux})

    def version(self, rubrique: RubriquePaie, data: dict) -> int:
        if rubrique.baremes.filter(date_effet=data["date_effet"]).exists():
            return 0
        enregistrer(rubrique, data, None)
        return 1
