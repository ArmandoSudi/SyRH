"""The providers' invoices, by hand and from a file. The criteria A are those of
specs/2026-12-28-invoice-entry/validation.md."""

import time
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.core.classeurs import FichierErrone, FichierInvalide
from apps.referentiels.test_access import member

from . import factures, factures_fichier
from .models import (
    ACTE_OBLIGATOIRE,
    FACTURE_EXISTE,
    FACTURE_FIGEE,
    FACTURE_PRESTATAIRE,
    PATIENT_OBLIGATOIRE,
    QUANTITE_POSITIVE,
    FactureSoins,
    LigneFacture,
)
from .test_bons import brut
from .tests import prestataire

URL = "/api/social/factures/"
LIGNES = "/api/social/lignes-facture/"
SOINS = date(2026, 11, 5)
LIGNE = {
    "numero_bon": "BS/26/00001", "patient": "Kabongo Jean", "date_soins": SOINS, "code": "C001",
    "libelle": "Consultation", "quantite": Decimal("2.00"), "prix_unitaire": Decimal("10.00"),
    "montant": Decimal("20.00"),
}  # fmt: skip


def corps(valeurs: dict) -> dict:
    return {k: str(v) for k, v in valeurs.items()}


class DonneesFactures:
    @classmethod
    def donnees_factures(cls):
        cls.social = member("factures-social", "Social")
        cls.hdf = prestataire("HDF", "Hôpital du Fleuve")
        cls.php = prestataire("PHP", "Pharmacie du Port")

    def entete(self, **autres):
        return {"prestataire": self.hdf, "numero": "F-12", "mois": date(2026, 11, 1),
                "date_facture": date(2026, 12, 2), "devise": "USD",
                "total_annonce": Decimal("20.00"), **autres}  # fmt: skip

    def facture(self, lignes=(), **autres) -> FactureSoins:
        facture = factures.creer(self.social, **self.entete(**autres))
        for ligne in lignes:
            factures.ajouter_ligne(facture, self.social, **{**LIGNE, **ligne})
        return facture

    def api(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.social)
        return client

    def erreurs(self, faire, *args, **kwargs) -> dict:
        with self.assertRaises(ValidationError) as ctx, transaction.atomic():
            faire(*args, **kwargs)
        if hasattr(ctx.exception, "error_dict"):
            return ctx.exception.message_dict
        return {"": ctx.exception.messages}


class Base(DonneesFactures, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.donnees_factures()


def fichier(prestataire, lignes) -> bytes:
    return factures_fichier.modele(prestataire, [LigneFacture(**{**LIGNE, **x}) for x in lignes])


def modifier(contenu: bytes, cellules: dict) -> bytes:
    wb = load_workbook(BytesIO(contenu))
    for ou, valeur in cellules.items():
        wb.worksheets[0][ou] = valeur
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


class FactureTests(Base):
    def test_the_number(self):  # A1
        premiere = self.facture()
        self.assertEqual(self.erreurs(self.facture, numero=" f-12 "), {"numero": [FACTURE_EXISTE]})
        with (
            self.assertRaisesMessage(IntegrityError, "facture_numero_unique"),
            transaction.atomic(),
        ):
            brut(FactureSoins(**self.entete(numero="f-12")))
        self.facture(prestataire=self.php)
        factures.annuler(premiere, "Doublon", self.social)
        self.facture()

    def test_what_was_written_is_kept(self):  # A2
        cas = [{"numero_bon": ""}, {"code": ""}, {"montant": Decimal("25.00")},
               {"date_soins": date(2026, 3, 1)}]  # fmt: skip
        lues = list(self.facture(cas).lignes.values(*factures.LIGNE))
        self.assertEqual(lues, [{**LIGNE, **c} for c in cas])

    def test_what_cannot_be_read(self):  # A3
        facture, client = self.facture(), self.api()
        for champ, valeurs, message in (
            ("patient", {"patient": " "}, PATIENT_OBLIGATOIRE),
            ("code", {"code": "", "libelle": ""}, ACTE_OBLIGATOIRE),
            ("quantite", {"quantite": "0"}, QUANTITE_POSITIVE),
            ("date_soins", {"date_soins": ""}, "Indiquez la date des soins."),
        ):
            with self.subTest(champ):
                envoi = {"facture": facture.pk, **corps(LIGNE), **valeurs}
                reponse = client.post(LIGNES, envoi, format="json")
                self.assertEqual((reponse.status_code, reponse.json()), (400, {champ: [message]}))
        self.assertFalse(facture.lignes.exists())
        for nom, valeurs in (("ligne_patient", {"patient": " "}),
                             ("ligne_acte", {"code": "", "libelle": ""}),
                             ("ligne_quantite_positive", {"quantite": 0}),
                             ("ligne_montants_positifs", {"montant": -1})):  # fmt: skip
            with (
                self.subTest(nom),
                self.assertRaisesMessage(IntegrityError, nom),
                transaction.atomic(),
            ):
                brut(LigneFacture(facture=facture, rang=1, **{**LIGNE, **valeurs}))

    def test_cancelled(self):  # A7
        facture = self.facture([{}])
        self.assertIn("motif", self.erreurs(factures.annuler, facture, " ", self.social))
        factures.annuler(facture, "Reçue deux fois", self.social)
        ligne = facture.lignes.get()
        contenu = fichier(self.hdf, [{}])
        for faire in (
            lambda: factures.corriger(facture, self.social, numero="X"),
            lambda: factures.annuler(facture, "x", self.social),
            lambda: factures.ajouter_ligne(facture, self.social, **LIGNE),
            lambda: factures.corriger_ligne(ligne, self.social, patient="X"),
            lambda: factures.retirer_ligne(ligne, self.social),
            lambda: factures.importer(facture, contenu, "f.xlsx", self.social),
        ):
            self.assertEqual(self.erreurs(faire), {"": [FACTURE_FIGEE]})
        for row in (facture, ligne):
            with self.assertRaises((PermissionError, RuntimeError)):
                row.delete()

    def test_the_provider(self):  # A8
        facture = self.facture()
        factures.corriger(facture, self.social, prestataire=self.php)
        ligne = factures.ajouter_ligne(facture, self.social, **LIGNE)
        change = {"prestataire": self.hdf}
        self.assertEqual(self.erreurs(factures.corriger, facture, self.social, **change),
                         {"prestataire": [FACTURE_PRESTATAIRE]})  # fmt: skip
        factures.corriger(facture, self.social, numero="F-13")
        factures.retirer_ligne(ligne, self.social)
        factures.corriger(facture, self.social, **change)


class FichierTests(Base):
    def test_the_same_lines(self):  # A4
        autre = {"numero_bon": "", "code": "", "libelle": "Pansement", "quantite": Decimal("1.50"),
                 "montant": Decimal("99.99")}  # fmt: skip
        lignes = [LIGNE, {**LIGNE, **autre}]
        contenu = fichier(self.hdf, lignes)
        self.assertEqual(factures_fichier.lire(contenu, self.hdf), lignes)
        contenu = modifier(contenu, {
            "A2": " bs/26/00001 ", "C2": datetime(2026, 11, 5), "C3": "05/11/2026", "G2": "10,00",
            "H2": "20,00", "H3": "=1+1",
        })  # fmt: skip
        self.assertEqual(self.lues_en_erreur(contenu), [(3, "Montant")])  # never calculated
        contenu = modifier(contenu, {"H3": 99.99})
        self.assertEqual(factures_fichier.lire(contenu, self.hdf), lignes)

    def lues_en_erreur(self, contenu):
        with self.assertRaises(FichierErrone) as ctx:
            factures_fichier.lire(contenu, self.hdf)
        return [(e["ligne"], e["colonne"]) for e in ctx.exception.erreurs]

    def test_the_errors(self):  # A5
        contenu = modifier(fichier(self.hdf, [{}] * 5), {
            "B2": None, "C3": "hier", "D4": None, "E4": None, "F5": 0, "G6": "15.000", "H6": -4,
        })  # fmt: skip
        attendues = [(2, "Patient"), (3, "Date des soins"), (4, "Code de l'acte"), (5, "Quantité"),
                     (6, "Prix unitaire"), (6, "Montant")]  # fmt: skip
        self.assertEqual(self.lues_en_erreur(contenu), attendues)
        envoi = {**corps(self.entete()), "prestataire": self.hdf.pk, "mois": "2026-11",
                 "fichier": SimpleUploadedFile("f.xlsx", contenu)}  # fmt: skip
        reponse = self.api().post(URL, envoi, format="multipart")
        self.assertEqual((reponse.status_code, reponse.json()["nombre"]), (400, 6))
        self.assertFalse(FactureSoins.objects.exists())

    def test_the_structure(self):
        for contenu in (b"x", fichier(self.php, [{}]), fichier(self.hdf, []),
                        modifier(fichier(self.hdf, [{}]), {"A1": "Bon"})):  # fmt: skip
            with self.assertRaises(FichierInvalide):
                factures_fichier.lire(contenu, self.hdf)

    def test_a_second_import(self):  # A6
        facture = self.facture()
        for n in (3, 2):
            contenu = fichier(self.hdf, [{}] * n)
            factures.importer(facture, contenu, f"f{n}.xlsx", self.social)
        lue = self.api().get(f"{URL}{facture.pk}/").json()
        self.assertEqual((lue["nombre"], lue["somme"], lue["fichier_nom"]),
                         (2, "40.00", "f2.xlsx"))  # fmt: skip
        self.assertEqual(LigneFacture.objects.filter(facture=facture).count(), 5)
        self.assertEqual(self.api().get(f"{URL}{facture.pk}/lignes/").json()["count"], 2)

    def test_the_log_and_the_volume(self):  # A9, A11
        facture = self.facture()
        contenu = fichier(self.hdf, [{"patient": f"Patient {i}"} for i in range(5000)])
        avant = EntreeAudit.objects.count()
        debut = time.perf_counter()
        factures.importer(facture, contenu, "f.xlsx", self.social)
        self.assertLess(time.perf_counter() - debut, 5)
        self.assertEqual(EntreeAudit.objects.count(), avant + 1)
        factures.ajouter_ligne(facture, self.social, **LIGNE)
        self.assertEqual(EntreeAudit.objects.count(), avant + 2)
        self.assertEqual(
            set(EntreeAudit.objects.filter(table__app_label="social").exclude(
                table__model="prestataire").values_list("module", flat=True)), {"social"},
        )  # fmt: skip
        client = self.api()
        client.get(URL)  # the rights of the user, read once
        with CaptureQueriesContext(connection) as grande:
            debut = time.perf_counter()
            lue = client.get(f"{URL}{facture.pk}/lignes/?q=patient 4999").json()
            self.assertLess(time.perf_counter() - debut, 0.3)
        self.assertEqual(lue["count"], 1)
        petite = self.facture([{}], numero="P")
        with CaptureQueriesContext(connection) as petites:
            client.get(f"{URL}{petite.pk}/lignes/")
        self.assertEqual(len(grande), len(petites))


class ApiTests(Base):
    def test_from_the_screen(self):
        client = self.api()
        envoi = {**corps(self.entete()), "prestataire": self.hdf.pk, "mois": "2026-11"}
        lue = client.post(URL, envoi, format="json").json()
        self.assertEqual((lue["mois"], lue["etat"], lue["nombre"], lue["somme"]),
                         ("2026-11", "saisie", 0, "0.00"))  # fmt: skip
        url = f"{URL}{lue['id']}/"
        ligne = client.post(LIGNES, {"facture": lue["id"], **corps(LIGNE)}, format="json").json()
        corrige = client.patch(f"{LIGNES}{ligne['id']}/", {"montant": "25"}, format="json").json()
        self.assertEqual((corrige["montant"], corrige["patient"]), ("25.00", "Kabongo Jean"))
        contenu = SimpleUploadedFile("f.xlsx", client.get(f"{url}excel/").content)
        lue = client.post(f"{url}importer/", {"fichier": contenu}, format="multipart").json()
        self.assertEqual((lue["nombre"], lue["somme"]), (1, "25.00"))
        ligne = client.get(f"{url}lignes/?q=consult").json()["results"][0]
        self.assertEqual(client.post(f"{LIGNES}{ligne['id']}/retirer/").status_code, 204)
        self.assertEqual(client.get(url).json()["nombre"], 0)
        self.assertEqual(client.patch(url, {"mois": "décembre"}, format="json").status_code, 400)
        lue = client.post(f"{url}annuler/", {"motif": "Doublon"}, format="json").json()
        self.assertEqual((lue["etat"], lue["motif_annulation"]), ("annulee", "Doublon"))
        for filtre, n in (("mois=2026-11", 1), ("mois=2026-10", 0), ("etat=saisie", 0),
                          (f"prestataire={self.hdf.pk}", 1), ("q=f-1", 1)):  # fmt: skip
            self.assertEqual(client.get(f"{URL}?{filtre}").json()["count"], n, filtre)
        self.assertEqual(client.get(f"{URL}modele/?prestataire={self.hdf.pk}").status_code, 200)

    def test_the_rights(self):  # A10
        facture = self.facture([{}])
        ligne = facture.lignes.get()
        lectures = [URL, f"{URL}{facture.pk}/", f"{URL}{facture.pk}/lignes/",
                    f"{URL}{facture.pk}/excel/"]  # fmt: skip
        ecritures = [
            ("post", URL), ("patch", f"{URL}{facture.pk}/"),
            ("post", f"{URL}{facture.pk}/annuler/"),
            ("post", f"{URL}{facture.pk}/importer/"), ("post", LIGNES),
            ("patch", f"{LIGNES}{ligne.pk}/"), ("post", f"{LIGNES}{ligne.pk}/retirer/"),
        ]  # fmt: skip
        for profil, lit, ecrit in (("Direction RH", 200, 403), ("Auditeur", 403, 403),
                                   ("Rémunération", 403, 403),
                                   ("Administrateur système", 403, 403)):  # fmt: skip
            client = self.api(member(f"f-{profil}", profil))
            with self.subTest(profil):
                self.assertEqual({client.get(u).status_code for u in lectures}, {lit})
                self.assertEqual({getattr(client, m)(u).status_code for m, u in ecritures}, {ecrit})
        chef = self.api(member("f-chef", "Chef de service — Social"))
        self.assertEqual(chef.post(f"{LIGNES}{ligne.pk}/retirer/").status_code, 204)
        self.assertEqual(APIClient().get(URL).status_code, 401)
