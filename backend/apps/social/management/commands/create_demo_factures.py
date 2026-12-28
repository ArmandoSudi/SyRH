"""A demo invoice (invoice entry D12): the demo hospital's, with lines the control will find right
and others wrong. Needs create_demo_agents. Refuses to run when DEBUG is off; does nothing once
invoices exist, so running it twice changes nothing."""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.social import factures
from apps.social.models import BonDeSoins, FactureSoins, Prestataire

CONSULTATION = ("C001", "Consultation de médecine générale", "25.00")
CHAMBRE = ("H001", "Journée d'hospitalisation, chambre commune", "45.00")
# The voucher a line gives, by its provider, its patient's first name and its order; what the line
# says otherwise than the voucher; the act; the quantity; the amount written.
LIGNES = [
    (("HDF", "Marie"), {}, CHAMBRE, 3, "135.00"),
    (("HDF", "Marie"), {}, ("L001", "Hémogramme complet", "15.00"), 1, "15.00"),
    # The price is above the price list.
    (("HDF", "Sarah"), {}, ("C001", "Consultation de médecine générale", "30.00"), 1, "30.00"),
    # 2 × 45 is 90.
    (("HDF", "Marie"), {"jours": 3}, CHAMBRE, 2, "95.00"),
    # No voucher, then an act the price list does not have.
    (None, {"patient": "Kalala Odette"}, CONSULTATION, 1, "25.00"),
    (("HDF", "Sarah"), {}, ("X900", "Frais de dossier", "10.00"), 1, "10.00"),
    # The voucher of another provider, given for somebody else.
    (("CMB", None), {"patient": "Mbala Pierre"}, CONSULTATION, 1, "25.00"),
]  # fmt: skip


class Command(BaseCommand):
    help = (
        "Charge une facture de soins fictive, pour la démonstration. Demande create_demo_users et "
        "create_demo_agents. "
        "Développement uniquement : refuse de s'exécuter quand DEBUG est désactivé."
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Factures de démonstration refusées : DEBUG est désactivé. "
                "Cette commande est réservée au développement."
            )
        call_command("create_demo_bons", stdout=self.stdout)
        call_command("create_demo_tarifs", stdout=self.stdout)
        creees = 0
        if not FactureSoins.objects.exists():
            with transaction.atomic():
                creees = self.facturer(get_user_model().objects.get(username="demo.social"))
        self.stdout.write(self.style.SUCCESS(f"Factures de démonstration : {creees} créées."))

    @staticmethod
    def bon(cle) -> BonDeSoins | None:
        code, prenom = cle
        bons = BonDeSoins.objects.filter(prestataire__code=code, urgence=False).order_by("pk")
        if prenom:
            return next((b for b in bons if prenom in b.beneficiaire_nom), None)
        return bons.first()

    def facturer(self, auteur) -> int:
        hier = timezone.localdate() - timedelta(days=1)
        lignes = []
        for cle, ecrit, (code, libelle, prix), quantite, montant in LIGNES:
            bon = self.bon(cle) if cle else None
            if cle and bon is None:
                continue
            jour = bon.date_emission + timedelta(days=ecrit.get("jours", 2)) if bon else hier
            lignes.append({
                "numero_bon": bon.numero if bon else "",
                "patient": ecrit.get("patient") or bon.beneficiaire_nom,
                "date_soins": min(jour, hier), "code": code, "libelle": libelle,
                "quantite": Decimal(quantite), "prix_unitaire": Decimal(prix),
                "montant": Decimal(montant),
            })  # fmt: skip
        mois = min(ligne["date_soins"] for ligne in lignes).replace(day=1)
        facture = factures.creer(
            auteur, prestataire=Prestataire.objects.get(code="HDF"), numero=f"HDF-{mois:%Y-%m}-118",
            mois=mois, date_facture=hier, devise="USD",
            # Ten dollars more than the lines.
            total_annonce=sum(ligne["montant"] for ligne in lignes) + 10,
        )  # fmt: skip
        for ligne in lignes:
            factures.ajouter_ligne(facture, auteur, **ligne)
        return 1
