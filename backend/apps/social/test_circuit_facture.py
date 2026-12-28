"""The decisions, the circuit and the statement of an invoice. The criteria A are those of
specs/2026-12-28-dispute-statement/validation.md."""

import re
import subprocess
from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction

from apps.referentiels.models import Cle, Parametre
from apps.referentiels.test_access import member
from apps.validations import services
from apps.validations.testing import D2015

from . import bons, controle, factures, releve_pdf, tarifs
from .models import (
    DECISION_BORNES,
    DECISION_INCOMPLETE,
    FACTURE_FIGEE,
    FactureSoins,
    LigneFacture,
    OrigineGrille,
)
from .releve_pdf import PAS_VALIDEE, RIEN_CONTESTE
from .test_bons import brut
from .test_controle import Base as ControleBase
from .test_controle import acte
from .test_factures import LIGNE, LIGNES, URL, fichier

MOTIF = "Prix convenu par téléphone"
REJET = "Vérifiez la deuxième ligne."
AVRIL = date(2026, 3, 21)


class Base(ControleBase):
    def seuil(self, valeur=500):
        Parametre.objects.create(cle=Cle.SEUIL_FACTURE, valeur=valeur, date_ouverture=D2015)

    def recue(self, *lignes, **entete) -> FactureSoins:
        """An invoice, its total being the sum of its lines."""
        lignes = [self.ligne(**x) for x in lignes]
        entete = {"total_annonce": sum(x["montant"] for x in lignes)} | entete
        return self.facture(lignes, **entete)

    def soumise(self, *lignes, **entete) -> FactureSoins:
        return factures.soumettre(self.recue(*lignes, **entete), self.social)

    def valider(self, facture) -> FactureSoins:
        services.valider(facture.operation, self.chef_bureau)
        facture.operation.refresh_from_db()
        if facture.operation.statut == "a_approuver":
            services.valider(facture.operation, self.directeur)
        return FactureSoins.objects.get(pk=facture.pk)


SANS = {"numero_bon": ""}


class DecisionTests(Base):
    def test_a_decision(self):  # A1, A2
        ligne = self.recue(SANS).lignes.get()
        for admis, motif, erreurs in (
            (Decimal(15), " ", {"motif": [DECISION_INCOMPLETE]}),
            (Decimal(21), MOTIF, {"admis": [DECISION_BORNES]}),
            (Decimal(-1), MOTIF, {"admis": [DECISION_BORNES]}),
        ):
            lues = self.erreurs(factures.decider_ligne, ligne, admis, motif, self.social)
            self.assertEqual(lues, erreurs)
        for nom, valeurs in (("ligne_decision_motivee", {"admis": 15}),
                             ("ligne_admis_borne", {"admis": 21, "motif_admis": "x"})):  # fmt: skip
            with self.assertRaisesMessage(IntegrityError, nom), transaction.atomic():
                brut(LigneFacture(facture=ligne.facture, rang=9, **self.ligne(**valeurs)))
        factures.decider_ligne(ligne, Decimal(15), MOTIF, self.social)
        fait = controle.controler(ligne.facture)
        self.assertEqual((fait.a_payer, fait.conteste, len(fait.lignes[0].anomalies)), (15, 5, 1))
        factures.corriger_ligne(ligne, self.social, patient="X")
        self.assertEqual(controle.controler(ligne.facture).a_payer, 0)
        factures.decider_ligne(ligne, Decimal(15), MOTIF, self.social)
        factures.decider_ligne(ligne, None, "", self.social)
        self.assertEqual(controle.controler(ligne.facture).a_payer, 0)

    def test_the_amount_to_pay(self):  # A3
        for i, (total, a_payer, conteste) in enumerate(((30, 30, 0), (50, 40, 10), (40, 40, 0))):
            facture = self.recue({}, {"date_soins": AVRIL}, numero=f"T{i}",
                                 total_annonce=Decimal(total))  # fmt: skip
            fait = controle.controler(facture)
            self.assertEqual((fait.a_payer, fait.conteste), (a_payer, conteste))
            factures.annuler(facture, "Essai", self.social)


class CircuitTests(Base):
    def test_frozen(self):  # A4, A8
        self.assertEqual(self.erreurs(self.soumise), {"": [factures.AUCUNE_LIGNE]})
        facture = self.soumise({}, numero="G1")
        ligne = facture.lignes.get()
        contenu = fichier(self.hdf, [{}])
        gestes = (
            lambda: factures.corriger(facture, self.social, numero="X"),
            lambda: factures.annuler(facture, "x", self.social),
            lambda: factures.ajouter_ligne(facture, self.social, **LIGNE),
            lambda: factures.corriger_ligne(ligne, self.social, patient="X"),
            lambda: factures.decider_ligne(ligne, Decimal(1), MOTIF, self.social),
            lambda: factures.retirer_ligne(ligne, self.social),
            lambda: factures.importer(facture, contenu, "f.xlsx", self.social),
            lambda: factures.soumettre(facture, self.social),
        )
        for _ in range(2):
            for faire in gestes:
                self.assertEqual(self.erreurs(faire), {"": [FACTURE_FIGEE]})
            if facture.operation.statut != "validee":
                facture = self.valider(facture)

    def test_what_was_submitted_is_kept(self):  # A5
        facture = self.soumise({"prix_unitaire": Decimal(25), "montant": Decimal(25)})
        lu = lambda: controle.controler(FactureSoins.objects.get(pk=facture.pk))  # noqa: E731
        self.assertEqual((facture.a_payer, lu().a_payer, lu().conteste), (20, 20, 5))
        tarifs.creer(self.hdf, date(2026, 1, 2), OrigineGrille.VIDE, None, [acte("C001", "10")])
        self.assertEqual(lu().a_payer, 20)
        self.assertEqual(lu().lignes[0].anomalies[0][1], "La grille donne 20,00 USD.")
        services.rejeter(facture.operation, self.chef_bureau, REJET)
        self.assertEqual(lu().a_payer, 10)
        self.assertEqual(factures.soumettre(facture, self.social).a_payer, 10)

    def test_when_the_direction_approves(self):  # A6
        self.assertIn("pas fixé", self.soumise({}).operation.motif_approbation)
        self.seuil()
        for i, (lignes, entete, texte) in enumerate((
            ([SANS], {}, "Montant contesté : 20,00 USD."),
            ([{"code": "S1", "prix_unitaire": 501, "montant": Decimal(501)}], {},
             "au-dessus du seuil de 500 USD"),
            ([{"code": "P1", "prix_unitaire": 5000, "montant": Decimal(5000)}],
             {"devise": "CDF"}, "Facture en CDF"),
            ([{"code": "S1", "prix_unitaire": 100, "montant": Decimal(100)}], {}, ""),
        )):  # fmt: skip
            if i == 1:
                tarifs.creer(self.hdf, date(2026, 1, 2), OrigineGrille.VIDE, None,
                             [acte("S1", "600"), acte("P1", "5000", "CDF")])  # fmt: skip
            with self.subTest(texte):
                bon = self.emettre(self.agent)
                lignes = [{"numero_bon": bon.numero, **x} for x in lignes]
                operation = self.soumise(*lignes, numero=f"D{i}", **entete).operation
                self.assertIn(texte, operation.motif_approbation)
                self.assertIs(operation.approbation_requise, bool(texte))

    def test_the_steps(self):  # A7
        facture = self.soumise(SANS)
        services.rejeter(facture.operation, self.chef_bureau, REJET)
        with self.assertRaises(PermissionDenied):
            factures.soumettre(facture, self.collegue)
        client = self.api()
        lue = client.get(f"{URL}{facture.pk}/").json()
        self.assertEqual((lue["etat"], lue["dernier_motif"], lue["modifiable"],
                          lue["peut_soumettre"]), ("rejetee", REJET, True, True))  # fmt: skip
        self.assertFalse(
            self.api(self.collegue).get(f"{URL}{facture.pk}/").json()["peut_soumettre"]
        )
        lue = client.post(f"{URL}{facture.pk}/soumettre/").json()
        self.assertEqual((lue["etat"], lue["a_payer"], lue["modifiable"]),
                         ("soumise", "0.00", False))  # fmt: skip
        services.valider(facture.operation, self.chef_bureau)
        self.assertEqual(client.get(f"{URL}?etat=a_approuver").json()["count"], 1)
        services.valider(facture.operation, self.directeur)
        for etat, n in (("validee", 1), ("saisie", 0), ("rejetee", 0), ("annulee", 0)):
            self.assertEqual(client.get(f"{URL}?etat={etat}").json()["count"], n, etat)


class DejaFactureTests(Base):
    def codes(self, facture):
        return [a.value for a, _ in controle.controler(facture).lignes[0].anomalies]

    def test_a_refused_line_can_come_back(self):  # A9
        self.valider(self.soumise({"code": "X9"}, numero="A"))
        self.assertEqual(self.statut(self.bon), "emis")
        self.assertEqual(self.codes(self.recue({}, numero="B")), [])
        self.assertEqual(self.statut(self.bon), "facture")

    def test_the_one_paid_first(self):  # A9
        avant = self.recue({}, numero="A")
        apres = self.recue({}, numero="B")
        factures.decider_ligne(apres.lignes.get(), Decimal(20), MOTIF, self.social)
        self.assertEqual(self.codes(avant), [])
        factures.soumettre(apres, self.social)
        self.assertEqual(self.codes(avant), ["deja_facture"])
        self.assertEqual(self.statut(self.bon), "facture")


def lire(pdf: bytes) -> str:
    commande = ["pdftotext", "-layout", "-", "-"]
    lu = subprocess.run(commande, input=pdf, capture_output=True)
    return re.sub(r"\s+", " ", lu.stdout.decode())


class ReleveTests(Base):
    def test_the_statement(self):  # A10
        ailleurs = self.emettre(self.engager("Ngoy"), chez=self.php)
        facture = self.recue({}, {"numero_bon": ailleurs.numero},
                             {"date_soins": AVRIL, "prix_unitaire": 25, "montant": Decimal(25)},
                             total_annonce=Decimal(70))  # fmt: skip
        self.assertEqual(self.erreurs(releve_pdf.releve, facture), {"": [PAS_VALIDEE]})
        url = f"{URL}{facture.pk}/releve/"
        self.assertEqual(self.api().get(url).status_code, 400)
        facture = self.valider(factures.soumettre(facture, self.social))
        self.assertEqual((facture.a_payer, facture.operation.statut), (40, "validee"))
        reponse = self.api().get(url)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        texte = lire(reponse.content)
        for attendu in (
            "Montant contesté 30,00 USD",
            "Montant à payer 40,00 USD",
            "Le patient n'est pas le bénéficiaire du bon.",
            "La grille donne 20,00",
        ):
            self.assertIn(attendu, texte)
        for tu in ("Ngoy", "Pharmacie"):
            self.assertNotIn(tu, texte)

    def test_nothing_contested(self):
        facture = self.valider(self.soumise({}))
        self.assertEqual(self.erreurs(releve_pdf.releve, facture), {"": [RIEN_CONTESTE]})

    def test_three_hundred_lines(self):  # A11
        long = {"numero_bon": "", "libelle": "Acte au nom très long " * 6, "patient": "N" * 60}
        facture = self.recue(*[long] * 300)
        pdf = releve_pdf.produire(controle.controler(facture))
        self.assertGreater(lire(pdf).count("Motif"), 5)
        self.assertIn("Montant à payer 0,00 USD", lire(pdf))


class DroitsTests(Base):
    def test_validations(self):  # A12
        facture = self.soumise({}, SANS)
        for user, voit in ((self.chef_bureau, True), (self.directeur, True), (self.social, True),
                           (self.attache, False), (member("r", "Rémunération"), False),
                           (member("a", "Auditeur"), False)):  # fmt: skip
            reponse = self.api(user).get(f"/api/validations/{facture.operation_id}/")
            with self.subTest(user=user):
                self.assertEqual(reponse.status_code, 200 if voit else 404)
        lue = self.api(self.chef_bureau).get("/api/validations/").json()
        self.assertEqual(lue[0]["facture"], {
            "id": facture.pk, "numero": "F-12", "prestataire": "Hôpital du Fleuve",
            "mois": "2026-11", "devise": "USD", "lignes": 2, "total_annonce": "40.00",
            "a_payer": "20.00", "conteste": "20.00",
        })  # fmt: skip

    def test_who_decides(self):  # A13
        facture = self.recue(SANS)
        ligne = f"{LIGNES}{facture.lignes.get().pk}/decision/"
        drh = self.api(self.directeur)
        self.assertEqual(drh.patch(ligne, {"admis": "5", "motif": MOTIF}).status_code, 403)
        self.assertEqual(drh.post(f"{URL}{facture.pk}/soumettre/").status_code, 403)
        client = self.api()
        lue = client.patch(ligne, {"admis": "5", "motif": MOTIF}, format="json").json()
        self.assertEqual((lue["admis"], lue["motif_admis"]), ("5.00", MOTIF))
        lue = client.get(f"{URL}{facture.pk}/controle/?anomalie=decidee").json()
        self.assertEqual((lue["count"], lue["totaux"]["a_payer"]), (1, "5.00"))
        self.assertIn("contesté", lue["approbation"])
        self.assertEqual(client.patch(ligne, {}, format="json").status_code, 400)
        client.patch(ligne, {"admis": None}, format="json")
        self.assertEqual(client.post(f"{URL}{facture.pk}/soumettre/").json()["a_payer"], "0.00")


class BonTests(Base):
    def test_a_refused_voucher_is_cancelled(self):
        self.valider(self.soumise({"code": "X9"}))
        bons.annuler(self.bon, "Jamais utilisé", self.social)
        self.assertEqual(self.statut(self.bon), "annule")
