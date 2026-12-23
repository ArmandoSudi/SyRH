"""The Excel file of a price list, its import and the comparisons: the worked cases K1 to K9 of
specs/2026-12-23-tariff-grid/validation.md."""

from datetime import date
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.core import classeurs
from apps.core.classeurs import FichierErrone, FichierInvalide
from apps.referentiels.test_access import member

from . import tarifs, tarifs_fichier
from .models import (
    DEVISE_INCONNUE,
    GRILLE_EXISTE,
    PRIX_POSITIF,
    GrilleTarifaire,
    Prestataire,
    Tarif,
)
from .tarifs_ecarts import comparer
from .test_tarifs import GRILLES, JUILLET, base, grille, ligne
from .tests import prestataire

# K1: what the hospital sends for 1 July.
K1 = [
    ("C01", "Consultation", "Consultations", 25, "USD"),
    ("R01", "Radiographie", "Imagerie", 35, "USD"),
    ("E01", "Échographie", "Imagerie", 60, "USD"),
]


def fichier(*lignes, feuille="Tarifs HDF", colonnes=tarifs_fichier.COLONNES) -> bytes:
    wb = Workbook()
    wb.active.title = feuille
    for valeurs in (colonnes, *lignes):
        wb.active.append(valeurs)
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


class LectureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hdf = prestataire("HDF")

    def erreurs(self, *lignes):
        with self.assertRaises(FichierErrone) as refus:
            tarifs_fichier.lire(fichier(*lignes), self.hdf)
        return [(e["ligne"], e["colonne"], e["message"]) for e in refus.exception.erreurs]

    def refus(self, contenu) -> str:
        with self.assertRaises(FichierInvalide) as refus:
            tarifs_fichier.lire(contenu, self.hdf)
        return str(refus.exception)

    def test_every_error_at_once(self):  # A7, K3
        self.assertEqual(
            self.erreurs(
                ("C01", "Consultation", "", 25, "USD"),
                ("c01", "Consultation", "", 25, "USD"),
                ("R01", "Radiographie", "", "abc", "USD"),
                ("E01", "Échographie", "", 60, None),
            ),
            [(3, "Code", tarifs_fichier.CODE_DOUBLE.format(ligne=2)),
             (4, "Prix unitaire", tarifs_fichier.PRIX_ILLISIBLE),
             (5, "Devise", "Devise obligatoire : USD ou CDF.")],
        )  # fmt: skip

    def test_what_a_row_needs(self):  # A4
        self.assertEqual(
            self.erreurs(
                (None, None, "Imagerie", None, "EUR"), ("X" * 31, "L" * 251, "", 1, "USD")
            ),
            [(2, "Code", "Code obligatoire."), (2, "Libellé", "Libellé obligatoire."),
             (2, "Devise", DEVISE_INCONNUE), (2, "Prix unitaire", "Prix obligatoire."),
             (3, "Code", tarifs_fichier.TROP_LONG.format(maximum=30)),
             (3, "Libellé", tarifs_fichier.TROP_LONG.format(maximum=250))],
        )  # fmt: skip

    def test_prices(self):  # K9, D9
        for ecrit, lu in ((19.999999999, "20.00"), ("15 000,50", "15000.50"), (12.5, "12.50"),
                          ("7", "7.00"), (0.01, "0.01")):  # fmt: skip
            with self.subTest(ecrit=ecrit):
                acte = tarifs_fichier.lire(fichier(("A", "A", "", ecrit, "USD")), self.hdf)[0]
                self.assertEqual(str(acte["prix"]), lu)
        for ecrit, message in (
            (12.345, tarifs_fichier.PRIX_DECIMALES), ("15.000", tarifs_fichier.PRIX_DECIMALES),
            (0, PRIX_POSITIF), (-5, PRIX_POSITIF), (0.00001, PRIX_POSITIF),
            (True, tarifs_fichier.PRIX_ILLISIBLE), ("NaN", tarifs_fichier.PRIX_ILLISIBLE),
            (10**10, tarifs_fichier.PRIX_TROP_GRAND),
        ):  # fmt: skip
            with self.subTest(ecrit=ecrit):
                self.assertEqual(
                    self.erreurs(("A", "A", "", ecrit, "USD")), [(2, "Prix unitaire", message)]
                )

    def test_files_refused_at_once(self):  # A8, K4
        colonnes = tarifs_fichier.COLONNES
        for contenu, message in (
            (b"PK rien", classeurs.PAS_XLSX),
            (b"x" * (classeurs.TAILLE_MAX + 1), classeurs.TROP_GROS),
            (fichier(*K1, feuille="Tarifs NGAL"), "« Tarifs NGAL »"),
            (fichier(*K1, feuille="Feuil1"), "La feuille « Tarifs HDF » manque"),
            (fichier(colonnes=colonnes[:4]), "La colonne « Devise » manque."),
            (fichier(colonnes=(*colonnes, "Remise")), "« Remise » n'est pas une colonne"),
            (fichier(colonnes=(*colonnes, "code")), "« code » est présente deux fois"),
            (fichier(), tarifs_fichier.VIDE),
            (fichier((None, " ", None, None, None)), tarifs_fichier.VIDE),
        ):
            with self.subTest(message=message):
                self.assertIn(message, self.refus(contenu))
        with mock.patch.object(tarifs_fichier, "ACTES_MAX", 2):
            self.assertEqual(self.refus(fichier(*K1)), "Le fichier dépasse 2 lignes.")

    def test_one_spelling_per_category(self):  # A6
        actes = tarifs_fichier.lire(
            fichier(("A", "A", "Écho", 1, "USD"), ("B", "B", " ECHO ", 1, "USD")), self.hdf
        )
        self.assertEqual([a["categorie"] for a in actes], ["Écho", "Écho"])

    def test_the_filled_template_gives_the_same_acts(self):  # A11, K8
        depart = [*base(), ligne("0012", "1.00", libelle="=1+1")]
        version = grille(self.hdf, lignes=depart)
        contenu = tarifs_fichier.modele(self.hdf, version.tarifs.all())
        lus = tarifs_fichier.lire(contenu, self.hdf)
        self.assertEqual(sorted(lus, key=lambda a: a["code"]),
                         sorted(depart, key=lambda a: a["code"]))  # fmt: skip
        self.assertEqual(comparer(depart, lus)["inchanges"], 4)
        vide = tarifs_fichier.modele(prestataire("A/B:C", "Autre"))
        self.assertEqual(load_workbook(BytesIO(vide)).sheetnames, ["Tarifs A-B-C", "Mode d'emploi"])


class ComparaisonTests(SimpleTestCase):
    def test_prices_currency_and_texts(self):  # K5, D16
        avant = [*base(), ligne("A", "10.00"), ligne("B", "10.00", libelle="Ancien")]
        apres = [
            ligne("C01", "25.00", libelle="Consultation", categorie="Consultations"),
            ligne("R01", "35.00", libelle="Radiographie", categorie="Imagerie"),
            ligne("L01", "7.00", "USD", libelle="Glycémie", categorie="Laboratoire"),
            ligne("A", "5.00"),
            ligne("B", "10.00", libelle="Nouveau"),
        ]
        ecarts = comparer(avant, apres)
        self.assertEqual(
            [(p["code"], p["prix_avant"], p["prix"], p["ecart"], p["pourcentage"])
             for p in ecarts["prix"]],
            [("L01", "15000.00", "7.00", None, None), ("A", "10.00", "5.00", "-5.00", "-50.0"),
             ("C01", "20.00", "25.00", "5.00", "25.0")],
        )  # fmt: skip
        self.assertEqual(ecarts["prix"][0]["devise_avant"], "CDF")
        self.assertEqual([(t["code"], t["libelle_avant"]) for t in ecarts["textes"]],
                         [("B", "Ancien")])  # fmt: skip
        self.assertEqual((ecarts["ajoutes"], ecarts["retires"], ecarts["inchanges"]), ([], [], 1))


class ImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.social = member("social", "Social")
        cls.hdf = prestataire("HDF")
        cls.janvier = grille(cls.hdf)

    def setUp(self):
        self.api = APIClient()
        self.api.force_login(self.social)

    def envoyer(self, action, contenu, jour="2026-07-01", api=None, **champs):
        corps = {"prestataire": self.hdf.pk, "date_effet": jour,
                 "fichier": SimpleUploadedFile("hdf.xlsx", contenu), **champs}  # fmt: skip
        return (api or self.api).post(f"{GRILLES}{action}/", corps, format="multipart")

    def enregistrer(self, contenu, jour="2026-07-01", **champs):
        vu = self.envoyer("apercu", contenu, jour).json()
        return vu, self.envoyer("importer", contenu, jour, empreinte=vu["empreinte"], **champs)

    def prix(self, code, jour):
        tarif = tarifs.prix_au(self.hdf, code, jour)
        return tarif and str(tarif.prix)

    def test_preview_then_save(self):  # K1, K2, A9, A10
        contenu = fichier(*K1)
        vu = self.envoyer("apercu", contenu)
        self.assertEqual(vu.status_code, 200, vu.content)
        self.assertEqual((GrilleTarifaire.objects.count(), Tarif.objects.count()), (1, 3))
        vu, reponse = self.enregistrer(contenu)
        self.assertEqual((vu["nombre"], vu["remplace"], vu["reference"], vu["inchanges"]),
                         (3, False, "2026-01-01", 1))  # fmt: skip
        self.assertEqual([(p["code"], p["ecart"], p["pourcentage"]) for p in vu["prix"]],
                         [("C01", "5.00", "25.0")])  # fmt: skip
        self.assertEqual([a["code"] for a in vu["ajoutes"]], ["E01"])
        self.assertEqual([a["code"] for a in vu["retires"]], ["L01"])
        self.assertEqual(reponse.status_code, 201, reponse.content)
        une = reponse.json()
        self.assertEqual((une["origine"], une["fichier_nom"], une["nombre"]),
                         ("import", "hdf.xlsx", 3))  # fmt: skip
        lue = self.api.get(f"{GRILLES}{une['id']}/comparaison/").json()
        self.assertEqual(lue, {c: vu[c] for c in lue})
        juin = date(2026, 6, 30)
        self.assertEqual((self.prix("C01", juin), self.prix("L01", juin)), ("20.00", "15000.00"))
        self.assertEqual((self.prix("C01", JUILLET), self.prix("L01", JUILLET)), ("25.00", None))

    def test_replace_the_version_of_the_same_date(self):  # K6
        self.enregistrer(fichier(*K1))
        contenu = fichier(("C01", "Consultation", "Consultations", 24, "USD"), *K1[1:])
        vu, reponse = self.enregistrer(contenu)
        self.assertTrue(vu["remplace"])
        self.assertEqual((reponse.status_code, reponse.json()),
                         (400, {"date_effet": [GRILLE_EXISTE]}))  # fmt: skip
        self.assertEqual(self.prix("C01", JUILLET), "25.00")
        _, reponse = self.enregistrer(contenu, remplacer=True)
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(self.prix("C01", JUILLET), "24.00")
        ancienne = GrilleTarifaire.objects.get(etat="remplacee")
        self.assertEqual(self.api.get(f"{GRILLES}{ancienne.pk}/tarifs/").json()["count"], 3)

    def test_what_changed_since_the_preview_is_refused(self):  # A9
        contenu = fichier(*K1)
        vu = self.envoyer("apercu", contenu).json()
        for changer in (
            lambda: None,
            lambda: grille(self.hdf, JUILLET, [ligne("C01", "9.00")]),
        ):
            changer()
            envoye = contenu if tarifs.en_usage_le(self.hdf, JUILLET) else fichier(*K1[:2])
            reponse = self.envoyer("importer", envoye, empreinte=vu["empreinte"], remplacer=True)
            self.assertEqual(reponse.json(), {"non_field_errors": [tarifs.APERCU_PERIME]})
        with self.assertRaisesMessage(ValidationError, tarifs.APERCU_PERIME):
            tarifs.importer(self.hdf, JUILLET, contenu, "", self.social, fichier_nom="x")

    def test_errors_save_nothing(self):  # A7
        contenu = fichier(*(("A", "", "", "x", "") for _ in range(100)))
        for action, champs in (("apercu", {}), ("importer", {"empreinte": "x"})):
            reponse = self.envoyer(action, contenu, **champs)
            self.assertEqual(reponse.status_code, 400)
            self.assertEqual((reponse.json()["nombre"], len(reponse.json()["erreurs"])), (399, 200))
        self.assertEqual(self.envoyer("apercu", b"rien").json(), {"fichier": [classeurs.PAS_XLSX]})
        self.assertEqual(GrilleTarifaire.objects.count(), 1)

    def test_who_downloads_and_imports(self):  # section 4
        contenu = fichier(*K1)
        une = f"{GRILLES}{self.janvier.pk}/"
        lectures = (f"{une}excel/", f"{une}comparaison/",
                    f"{GRILLES}modele/?prestataire={self.hdf.pk}")  # fmt: skip
        for user, lit, ecrit in (
            (None, 401, 401), (member("drh", "Direction RH"), 200, 403),
            (member("auditeur", "Auditeur"), 403, 403),
            (member("chef", "Chef de service — Social"), 200, 200),
        ):  # fmt: skip
            api = APIClient()
            if user:
                api.force_login(user)
            with self.subTest(user=user):
                for url in lectures:
                    self.assertEqual(api.get(url).status_code, lit, url)
                self.assertEqual(self.envoyer("apercu", contenu, api=api).status_code, ecrit)
                if ecrit != 200:
                    reponse = self.envoyer("importer", contenu, api=api, empreinte="x")
                    self.assertEqual(reponse.status_code, ecrit)
        nom = self.api.get(lectures[0])["Content-Disposition"]
        self.assertIn("tarifs-HDF-2026-01-01.xlsx", nom)

    def test_queries_do_not_grow(self):  # A14
        petite = grille(self.hdf, JUILLET, [ligne("A", "1.00")])
        grande = grille(self.hdf, date(2026, 8, 1), [ligne(f"A{i}", "1.00") for i in range(80)])
        with CaptureQueriesContext(connection) as avant:
            self.api.get(f"{GRILLES}{petite.pk}/comparaison/")
        with self.assertNumQueries(len(avant)):
            self.api.get(f"{GRILLES}{grande.pk}/comparaison/")


class DemoTests(TestCase):
    def lancer(self, commande, *args, **options):
        call_command(commande, *args, stdout=StringIO(), **options)

    def test_refused_without_debug(self):  # A17
        for commande, args in (("create_demo_tarifs", ()), ("fichier_tarifs_demo", ("x.xlsx",))):
            with self.assertRaisesMessage(CommandError, "DEBUG est désactivé"):
                self.lancer(commande, *args)
        self.assertFalse(GrilleTarifaire.objects.exists())

    @override_settings(DEBUG=True)
    def test_demo_data_and_files(self):  # A17
        for _ in range(2):
            self.lancer("create_demo_tarifs")
            self.assertEqual((GrilleTarifaire.objects.count(), Tarif.objects.count()), (3, 30))
        hdf = Prestataire.objects.get(code="HDF")
        with TemporaryDirectory() as dossier:
            bon, faux = Path(dossier) / "bon.xlsx", Path(dossier) / "faux.xlsx"
            self.lancer("fichier_tarifs_demo", bon)
            self.lancer("fichier_tarifs_demo", faux, erreurs=True)
            with self.assertRaisesMessage(CommandError, "existe déjà"):
                self.lancer("fichier_tarifs_demo", bon)
            vu = tarifs.apercu(hdf, date(2099, 1, 1), bon.read_bytes())
            with self.assertRaises(FichierErrone) as refus:
                tarifs.apercu(hdf, date(2099, 1, 1), faux.read_bytes())
        self.assertEqual(
            (len(vu["prix"]), len(vu["ajoutes"]), len(vu["retires"]), vu["inchanges"]),
            (2, 1, 1, 10),
        )
        self.assertEqual(len(refus.exception.erreurs), 4)
