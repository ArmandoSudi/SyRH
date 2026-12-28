"""The control of the invoices, and the status « Facturé ». The criteria A are those of
specs/2026-12-28-invoice-control/validation.md."""

import time
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.referentiels.test_access import member
from apps.validations import services

from . import bons, controle, factures, tarifs
from .bons import DEJA_FACTURE
from .models import (
    LigneFacture,
    OrigineGrille,
    numero_de_bon,
)
from .test_bons_statut import StatutBase
from .test_factures import LIGNES, URL, DonneesFactures
from .tests import convention, prestataire

SOINS = date(2026, 3, 20)


def acte(code, prix, devise="USD"):
    return {"code": code, "libelle": code, "categorie": "", "prix": Decimal(prix),
            "devise": devise}  # fmt: skip


class Base(DonneesFactures, StatutBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.php = prestataire("PHA", "Pharmacie du Port")
        convention(cls.php, date(2020, 1, 1))
        tarifs.creer(cls.hdf, date(2026, 1, 1), OrigineGrille.VIDE, None,
                     [acte("C001", "20"), acte("P1", "5000", "CDF")])  # fmt: skip
        cls.agent = cls.engager()

    def setUp(self):
        super().setUp()
        self.bon = self.emettre(self.agent)

    def ligne(self, **autres) -> dict:
        return {"numero_bon": self.bon.numero, "patient": self.bon.beneficiaire_nom,
                "date_soins": SOINS, "code": "C001", "quantite": Decimal(1),
                "prix_unitaire": Decimal(20), "montant": Decimal(20), **autres}  # fmt: skip

    def controler(self, *lignes, **entete):
        entete = {"total_annonce": sum(x["montant"] for x in lignes)} | entete
        facture = self.facture([self.ligne(**x) for x in lignes], **entete)
        return controle.controler(facture)

    def lu(self, *lignes, **entete) -> list:
        """By line: the anomalies found and the amount contested."""
        lignes = [self.ligne(**x) for x in lignes]
        return [([code.value for code, _ in c.anomalies], c.conteste)
                for c in self.controler(*lignes, **entete).lignes]  # fmt: skip


class NumeroTests(SimpleTestCase):
    def test_one_form(self):
        for saisie, lu in (("bs-26-12", "BS/26/00012"), (" BS/26/00012 ", "BS/26/00012"),
                           ("BS26 0012", "BS/26/00012"), ("BS/26/123456", "BS/26/123456"),
                           ("carnet 7", "CARNET 7"), ("", "")):  # fmt: skip
            self.assertEqual(numero_de_bon(saisie), lu)


class ControleTests(Base):
    def test_a_line_that_agrees(self):  # A1
        moins = {
            "prix_unitaire": Decimal(18),
            "montant": Decimal(18),
            "date_soins": self.bon.date_fin,
        }
        self.assertEqual(self.lu({}, moins), [([], 0), ([], 0)])

    def test_each_anomaly(self):  # A2
        annule = self.emettre(self.agent)
        bons.annuler(annule, "Erreur", self.social)
        ailleurs = self.emettre(self.agent, chez=self.php)
        attente = self.urgence()
        cas = (
            ("sans_bon", {"numero_bon": ""}, 20),
            ("sans_bon", {"numero_bon": "BS/26/99999"}, 20),
            ("sans_bon", {"numero_bon": attente.numero}, 20),
            ("bon_annule", {"numero_bon": annule.numero}, 20),
            ("hors_validite", {"date_soins": date(2026, 3, 9)}, 20),
            ("hors_validite", {"date_soins": date(2026, 4, 9)}, 20),
            ("patient", {"patient": "Quelqu'un d'autre"}, 20),
            ("prestataire", {"numero_bon": ailleurs.numero}, 20),
            ("hors_grille", {"code": "X9"}, 20),
            ("hors_grille", {"code": "", "libelle": "Consultation"}, 20),
            ("devise", {"code": "P1"}, 20),
            ("prix", {"prix_unitaire": Decimal(25), "montant": Decimal(25)}, 5),
            ("calcul", {"montant": Decimal(24)}, 4),
        )
        for i, (code, ecart, conteste) in enumerate(cas):
            with self.subTest(code, ecart=ecart):
                facture = self.facture([self.ligne(**ecart)], numero=f"C{i}")
                self.assertEqual(
                    [([a.value for a, _ in c.anomalies], c.conteste)
                     for c in controle.controler(facture).lignes],
                    [([code], conteste)],
                )  # fmt: skip
                factures.annuler(facture, "Essai", self.social)

    def test_two_at_once(self):  # A3, A4
        lue = self.lu(
            {"quantite": Decimal(2), "prix_unitaire": Decimal(25), "montant": Decimal(60)},
            {"quantite": Decimal(2), "montant": Decimal(30), "date_soins": date(2026, 3, 21)},
        )
        self.assertEqual(lue, [(["prix", "calcul"], 20), (["calcul"], 0)])

    def test_the_patient(self):  # A5
        for ecrit, bien in (
            ("jean KABONGO", True),
            ("Kabongo Mbùyi Jéan", True),
            ("KABONGO, Mbuyi-Jean", True),
            ("Jean", False),
            ("Kabongo Paul", False),
            ("Kabongo Mbuyi Jean Marie", False),
        ):
            self.assertIs(controle.meme_personne(ecrit, "Kabongo Mbuyi Jean"), bien, ecrit)
        self.assertTrue(controle.meme_personne("jose", "José"))

    def test_one_voucher_several_lines(self):  # A6
        demain = {"date_soins": date(2026, 3, 21)}
        self.assertEqual(self.lu({}, demain, {}), [([], 0), ([], 0), (["deja_facture"], 20)])

    def test_two_invoices(self):  # A7
        avant = self.facture([self.ligne()], numero="A")
        apres = self.facture([self.ligne()], numero="B")
        codes = lambda f: [a.value for a, _ in controle.controler(f).lignes[0].anomalies]  # noqa: E731
        self.assertEqual((codes(avant), codes(apres)), ([], ["deja_facture"]))
        factures.retirer_ligne(avant.lignes.get(), self.social)
        self.assertEqual(codes(apres), [])
        factures.ajouter_ligne(avant, self.social, **self.ligne())
        self.assertEqual(codes(apres), ["deja_facture"])
        factures.annuler(avant, "Doublon", self.social)
        self.assertEqual(codes(apres), [])

    def test_the_price_of_the_day(self):  # A8, A11
        tarifs.creer(self.hdf, date(2026, 3, 21), OrigineGrille.VIDE, None, [acte("C001", "15")])
        demain = {"date_soins": date(2026, 3, 21)}
        self.assertEqual(self.lu({}, demain), [([], 0), (["prix"], 5)])
        lecteur = tarifs.LecteurDePrix(self.hdf, ["C001", "P1"])
        for code in ("C001", "P1"):
            for jour in (date(2025, 12, 31), date(2026, 1, 1), SOINS, date(2026, 3, 21)):
                self.assertEqual(lecteur.prix(code, jour), tarifs.prix_au(self.hdf, code, jour))
        avant = {"date_soins": date(2025, 12, 31)}
        self.assertIn("hors_grille", self.lu(avant, numero="F-13")[0][0])

    def test_the_total(self):  # A9
        lignes = [self.ligne(), self.ligne(date_soins=date(2026, 3, 21))]
        for i, (total, ecart, conteste) in enumerate(((50, 10, 10), (30, -10, 0), (40, 0, 0))):
            fait = controle.controler(self.facture(lignes, numero=f"T{i}", total_annonce=total))
            self.assertEqual((fait.ecart_total, fait.conteste, fait.admis), (ecart, conteste, 40))
            factures.annuler(fait.facture, "Essai", self.social)


class FactureStatutTests(Base):
    def test_the_status(self):  # A10
        facture = self.facture([self.ligne(numero_bon=self.bon.numero.lower())])
        ligne = facture.lignes.get()
        self.assertEqual(self.statut(self.bon), "facture")
        for faire in (lambda: bons.annuler(self.bon, "x", self.social),
                      lambda: self.utiliser(self.bon)):  # fmt: skip
            self.assertEqual(self.erreurs(faire), {"": [DEJA_FACTURE]})
        client = self.api()
        lus = client.get("/api/social/bons/?statut=facture").json()["results"]
        self.assertEqual([(b["numero"], b["statut_libelle"]) for b in lus],
                         [(self.bon.numero, "Facturé")])  # fmt: skip
        factures.retirer_ligne(ligne, self.social)
        self.assertEqual(self.statut(self.bon), "emis")
        self.utiliser(self.bon)

    def test_only_its_provider_and_a_voucher_that_counts(self):
        attente = self.urgence()
        self.facture([self.ligne()], prestataire=self.php)
        self.facture([self.ligne(numero_bon=attente.numero)], prestataire=attente.prestataire)
        self.assertEqual((self.statut(self.bon), self.statut(attente)), ("emis", ""))
        services.valider(attente.operation, self.chef_bureau)
        self.assertEqual(self.statut(attente), "facture")


class ApiTests(Base):
    def test_from_the_screen(self):  # A13
        facture = self.facture([self.ligne(), self.ligne(numero_bon=""),
                                self.ligne(code="C001", prix_unitaire=30, montant=30,
                                           date_soins=date(2026, 3, 21))],
                               total_annonce=Decimal(75))  # fmt: skip
        url = f"{URL}{facture.pk}/"
        lue = self.api().get(f"{url}controle/").json()
        self.assertEqual(
            lue["totaux"],
            {
                "somme": "70.00",
                "a_payer": "40.00",
                "conteste": "35.00",
                "ecart_total": "5.00",
                "lignes": 3,
                "en_anomalie": 2,
            },
        )
        self.assertEqual([(a["code"], a["nombre"]) for a in lue["anomalies"]],
                         [("sans_bon", 1), ("prix", 1)])  # fmt: skip
        self.assertEqual(lue["count"], 2)
        lue = self.api().get(f"{url}controle/?anomalie=prix").json()
        self.assertEqual([(x["conteste"], x["anomalies"][0]["message"]) for x in lue["results"]],
                         [("10.00", "La grille donne 20,00 USD.")])  # fmt: skip
        wb = load_workbook(BytesIO(self.api().get(f"{url}ecarts/").content))
        lignes = list(wb.worksheets[0].iter_rows(min_row=2, values_only=True))
        self.assertEqual([(r[0], r[9]) for r in lignes], [(2, 20), (3, 10)])
        self.assertIn(("Montant contesté", 35), list(wb["Totaux"].iter_rows(values_only=True)))
        for profil, attendu in (("Direction RH", 200), ("Auditeur", 403), ("Rémunération", 403)):
            client = self.api(member(f"c-{profil}", profil))
            for suite in ("controle/", "ecarts/"):
                self.assertEqual(client.get(url + suite).status_code, attendu, profil)
        self.assertEqual(APIClient().get(f"{url}controle/").status_code, 401)
        ligne = facture.lignes.get(numero_bon="")
        self.api().patch(
            f"{LIGNES}{ligne.pk}/",
            {"numero_bon": self.bon.numero, "date_soins": "2026-03-22"},
            format="json",
        )
        self.assertEqual(self.api().get(f"{url}controle/").json()["count"], 1)


class VolumeTests(Base):
    def test_five_thousand_lines(self):  # A12
        facture = self.facture([self.ligne()])
        with CaptureQueriesContext(connection) as petite:
            controle.controler(facture)
        LigneFacture.objects.bulk_create(
            [
                LigneFacture(facture=facture, rang=i, **self.ligne(numero_bon=f"BS/26/{i:05d}"))
                for i in range(2, 5001)
            ]
        )
        with CaptureQueriesContext(connection) as grande:
            debut = time.perf_counter()
            fait = controle.controler(facture)
            self.assertLess(time.perf_counter() - debut, 2)
        self.assertEqual((len(fait.lignes), len(fait.en_anomalie)), (5000, 4999))
        self.assertEqual(len(petite), len(grande))
