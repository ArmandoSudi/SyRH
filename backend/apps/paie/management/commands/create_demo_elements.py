"""Demo pay items added by Rémunération, and the entries of the month (typed items plan 4.1): a
gain per grade, a gain at a rate, a bonus typed for three agents, a quantity × rate for one and an
advance. The items open this month, so the earlier ones keep their figures. Needs the demo scales,
the demo agents of the calculation and a month in progress. Refuses to run when DEBUG is off;
running it twice changes nothing."""

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.agents.models import Agent
from apps.paie import baremes, saisies
from apps.paie.models import EtatPeriode, PeriodePaie, RubriquePaie, SaisiePaie
from apps.paie.periodes import blocage

from .create_demo_baremes import HAUSSE_2025, SALAIRES, arrondi, grades_au

AUTEUR = "demo.remuneration"

# code, label, English label, mode, base, order among the gains
RUBRIQUES = [
    ("FON", "Prime de fonction", "Function bonus", "bareme_grade", "", 80),
    ("REND", "Prime de rendement", "Performance bonus", "taux_base", "salaire_base", 81),
    ("GRAT", "Gratification", "Gratuity", "montant_saisi", "", 82),
    ("MISS", "Indemnité de mission", "Mission allowance", "quantite_taux", "", 83),
]
PART_FONCTION = Decimal("0.05")  # of the base salary (fictional)
TAUX_RENDEMENT = "3"

# code, numbers in the matricules, values, reason
SAISIES = [
    ("GRAT", ("0020", "0022", "0023"), {"montant": "100"}, "Décision DEC/DG/905"),
    ("MISS", ("0023",), {"quantite": "3", "taux_unitaire": "25"}, "Mission à Matadi, 3 jours"),
    ("AVA", ("0022",), {"montant": "150"}, "Avance demandée par l'agent"),
]


class Command(BaseCommand):
    help = (
        "Charge des rubriques de paie ajoutées et les éléments saisis du mois. Demande "
        "create_demo_baremes, create_demo_calcul et create_demo_periodes. Développement "
        "uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Éléments de paie de démonstration refusés : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        auteur = get_user_model().objects.filter(username=AUTEUR).first()
        periode = next(
            (p for p in PeriodePaie.objects.all() if p.etat == EtatPeriode.EN_COURS), None
        )
        mois = periode.mois if periode else timezone.localdate().replace(day=1)
        if auteur is None or len(grades_au(mois)) != len(SALAIRES):
            raise CommandError(
                "Lancez d'abord create_demo_users, create_demo_baremes, create_demo_calcul et "
                "create_demo_periodes."
            )
        with transaction.atomic():
            rubriques = sum(self.rubrique(mois, auteur, *ligne) for ligne in RUBRIQUES)
            nombre = 0
            if periode is not None and not blocage(periode):
                nombre = sum(self.saisir(periode, auteur, *ligne) for ligne in SAISIES)
        self.stdout.write(
            self.style.SUCCESS(
                f"Éléments de paie de démonstration : {rubriques} rubriques et {nombre} saisies "
                "créées."
            )
        )

    def rubrique(self, mois: date, auteur, code, libelle, libelle_en, mode, base, ordre) -> int:
        if RubriquePaie.objects.filter(code=code).exists():
            return 0
        rubrique = RubriquePaie.objects.create(
            code=code, libelle=libelle, libelle_en=libelle_en, nature="gain", mode_calcul=mode,
            base=base, ordre=ordre, date_ouverture=mois, cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        if code == "REND":
            data = {"date_effet": mois, "taux": TAUX_RENDEMENT}
            baremes.enregistrer(rubrique, data, auteur)
        elif code == "FON":
            montants = [
                {"grade": g.pk, "montant": arrondi(Decimal(s) * HAUSSE_2025 * PART_FONCTION)}
                for g, s in zip(grades_au(mois), SALAIRES, strict=True)
            ]
            data = {"date_effet": mois, "montants": montants}
            baremes.enregistrer(rubrique, data, auteur)
        return 1

    def saisir(self, periode, auteur, code, numeros, valeurs, motif) -> int:
        rubrique = RubriquePaie.objects.ouvertes(periode.mois).get(code=code)
        if SaisiePaie.objects.filter(periode=periode, rubrique=rubrique).exists():
            return 0
        agents = [
            a for n in numeros for a in Agent.objects.filter(matricule__startswith=f"ARPTC/{n}/")
        ]
        if not agents:
            return 0
        faites = saisies.enregistrer(periode, rubrique, agents, {**valeurs, "motif": motif}, auteur)
        return len(faites)
