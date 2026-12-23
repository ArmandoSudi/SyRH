"""The versions of the price lists and their acts (specs/2026-12-23-tariff-grid/validation.md)."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.test_access import member

from . import tarifs
from .models import (
    ACTE_EXISTE,
    GRILLE_EXISTE,
    GRILLE_FIGEE,
    GRILLE_PRESTATAIRE_FIXE,
    PRIX_POSITIF,
    GrilleTarifaire,
    OrigineGrille,
    Tarif,
)
from .tests import erreurs, prestataire

GRILLES = "/api/social/grilles/"
TARIFS = "/api/social/tarifs/"
JANVIER, JUILLET = date(2026, 1, 1), date(2026, 7, 1)


def ligne(code, prix, devise="USD", libelle=None, categorie=""):
    return {"code": code, "libelle": libelle or f"Acte {code}", "categorie": categorie,
            "prix": Decimal(prix), "devise": devise}  # fmt: skip


def base():
    """The grid of the worked cases."""
    return [
        ligne("C01", "20.00", libelle="Consultation", categorie="Consultations"),
        ligne("R01", "35.00", libelle="Radiographie", categorie="Imagerie"),
        ligne("L01", "15000.00", "CDF", libelle="Glycémie", categorie="Laboratoire"),
    ]


def grille(de, jour=JANVIER, lignes=None, **options):
    lignes = base() if lignes is None else lignes
    return tarifs.creer(de, jour, OrigineGrille.IMPORT, None, lignes, **options)


class VersionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hdf = prestataire("HDF")
        cls.janvier = grille(cls.hdf)

    def prix(self, code, jour):
        tarif = tarifs.prix_au(self.hdf, code, jour)
        return tarif and (tarif.prix, tarif.devise)

    def test_a_version_applies_until_the_next_one(self):  # A1
        juillet = grille(self.hdf, JUILLET, [ligne("C01", "25.00")])
        self.assertIsNone(tarifs.grille_au(self.hdf, date(2025, 12, 31)))
        self.assertIsNone(self.prix("C01", date(2025, 12, 31)))
        self.assertEqual(tarifs.grille_au(self.hdf, JANVIER), self.janvier)
        self.assertEqual(self.prix("c01 ", date(2026, 6, 30)), (Decimal("20.00"), "USD"))
        self.assertEqual(self.prix("L01", date(2026, 6, 30)), (Decimal("15000.00"), "CDF"))
        self.assertEqual(tarifs.grille_au(self.hdf, JUILLET), juillet)
        self.assertEqual(self.prix("C01", JUILLET), (Decimal("25.00"), "USD"))
        self.assertIsNone(self.prix("L01", JUILLET))
        self.assertIsNone(tarifs.grille_au(prestataire("X", "X"), JUILLET))

    def test_one_version_in_use_per_date(self):  # A2
        with self.assertRaisesMessage(ValidationError, GRILLE_EXISTE):
            grille(self.hdf)
        double = GrilleTarifaire(prestataire=self.hdf, date_effet=JANVIER, origine="vide")
        self.assertIn("__all__", erreurs(double))
        with (
            self.assertRaisesMessage(IntegrityError, "grille_une_version_par_date"),
            transaction.atomic(),
        ):
            GrilleTarifaire.objects.bulk_create([double])
        nouvelle = grille(self.hdf, lignes=[ligne("C01", "24.00")], remplacer=True)
        self.janvier.refresh_from_db()
        self.assertEqual((self.janvier.etat, self.janvier.tarifs.count()), ("remplacee", 3))
        self.assertEqual(tarifs.grille_au(self.hdf, JANVIER), nouvelle)
        tarifs.annuler(nouvelle, None)
        self.assertIsNone(tarifs.grille_au(self.hdf, JANVIER))
        grille(self.hdf)  # the date is free again

    def test_cancelled_the_one_before_goes_on(self):  # K7
        juillet = grille(self.hdf, JUILLET, [ligne("C01", "25.00")])
        tarifs.annuler(juillet, None)
        self.assertEqual(self.prix("C01", date(2026, 7, 2)), (Decimal("20.00"), "USD"))
        self.assertIsNotNone(self.prix("L01", date(2026, 7, 2)))

    def test_date_provider_and_deletion(self):  # A3
        juillet = grille(self.hdf, JUILLET)
        with self.assertRaisesMessage(ValidationError, GRILLE_EXISTE):
            tarifs.changer_date(juillet, JANVIER, None)
        tarifs.changer_date(juillet, JUILLET, None)  # its own date is no collision
        tarifs.changer_date(juillet, date(2026, 8, 1), None)
        self.assertEqual(self.prix("C01", JUILLET), (Decimal("20.00"), "USD"))
        juillet.refresh_from_db()
        juillet.prestataire = prestataire("X", "X")
        self.assertEqual(erreurs(juillet)["prestataire"], [GRILLE_PRESTATAIRE_FIXE])
        for obj in (self.janvier, self.janvier.tarifs.first()):
            with self.assertRaises(PermissionError):
                obj.delete()
        droits = Permission.objects.filter(content_type__app_label="social")
        self.assertFalse(droits.filter(codename__startswith="delete").exists())

    def test_copy_then_correct_by_hand(self):  # K10
        with self.assertRaisesMessage(ValidationError, tarifs.RIEN_A_COPIER):
            tarifs.copier(self.hdf, JANVIER, None)
        retire = self.janvier.tarifs.get(code="R01")
        retire.retire = True
        retire.save()
        copie = tarifs.copier(self.hdf, date(2026, 9, 1), None)
        self.assertEqual(list(copie.tarifs.values_list("code", flat=True)), ["C01", "L01"])
        acte = copie.tarifs.get(code="C01")
        acte.prix = Decimal("26.00")
        acte.full_clean()
        acte.save()
        self.assertEqual(self.prix("C01", date(2026, 8, 31)), (Decimal("20.00"), "USD"))
        self.assertEqual(self.prix("C01", date(2026, 9, 1)), (Decimal("26.00"), "USD"))


class ActesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.grille = grille(prestataire("HDF"))

    def acte(self, **valeurs):
        return Tarif(grille=self.grille, **{**ligne("E01", "60.00"), **valeurs})

    def refuse(self, contrainte, **valeurs):
        with self.assertRaisesMessage(IntegrityError, contrainte), transaction.atomic():
            Tarif.objects.bulk_create([self.acte(**valeurs)])

    def test_what_an_act_needs(self):  # A4
        vide = Tarif(grille=self.grille)
        self.assertEqual(set(erreurs(vide)), {"code", "libelle", "prix", "devise"})
        self.assertEqual(erreurs(self.acte()), {})
        for prix in ("0", "-5"):
            self.assertEqual(erreurs(self.acte(prix=Decimal(prix)))["prix"], [PRIX_POSITIF])
        self.assertIn("devise", erreurs(self.acte(devise="EUR")))
        self.refuse("tarif_prix_positif", prix=0)
        self.refuse("tarif_devise_connue", devise="EUR")
        self.refuse("tarif_renseigne", libelle=" ")
        self.refuse("tarif_renseigne", code="e01")

    def test_the_code_once_per_version(self):  # A5
        self.assertEqual(erreurs(self.acte(code=" c01 "))["code"], [ACTE_EXISTE])
        self.refuse("tarif_acte_unique", code="C01")
        ancien = self.grille.tarifs.get(code="C01")
        ancien.retire = True
        ancien.save()
        nouveau = self.acte(code="c01")
        self.assertEqual(erreurs(nouveau), {})
        nouveau.save()
        self.assertEqual(nouveau.code, "C01")

    def test_one_spelling_per_category(self):  # A6
        acte = self.acte(categorie="  LABORATOIRE ")
        acte.save()
        self.assertEqual(acte.categorie, "Laboratoire")
        acte = self.acte(code="E03", categorie="Écho")
        acte.save()
        autre = self.acte(code="E02", categorie="echo")
        autre.save()
        self.assertEqual(autre.categorie, "Écho")

    def test_a_version_set_aside_accepts_nothing(self):  # A12
        acte = self.grille.tarifs.first()
        tarifs.annuler(self.grille, None)
        for fonction, args in ((tarifs.annuler, ()), (tarifs.changer_date, (JUILLET,))):
            with self.assertRaisesMessage(ValidationError, GRILLE_FIGEE):
                fonction(self.grille, *args, None)
        acte.refresh_from_db()
        self.assertEqual(erreurs(acte)["__all__"], [GRILLE_FIGEE])


class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.social = member("social", "Social")
        cls.drh = member("drh", "Direction RH")
        cls.auditeur = member("auditeur", "Auditeur")
        cls.hdf = prestataire("HDF")
        cls.janvier = grille(cls.hdf)

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_login(user)
        return client

    def test_who_reads_and_writes(self):  # section 4
        autres = [
            member(f"autre{i}", groupe)
            for i, groupe in enumerate(
                (
                    "Gestion de carrière",
                    "Administration du personnel",
                    "Rémunération",
                    "Formation",
                    "Administrateur système",
                )  # fmt: skip
            )
        ]
        cas = [
            (None, 401, 401), (self.social, 200, None),
            (member("chef", "Chef de service — Social"), 200, None), (self.drh, 200, 403),
            (self.auditeur, 403, 403), (member("personne"), 403, 403),
            *((a, 403, 403) for a in autres),
        ]  # fmt: skip
        acte = self.janvier.tarifs.first()
        une = f"{GRILLES}{self.janvier.pk}/"
        for user, lit, ecrit in cas:
            with self.subTest(user=user):
                api = self.api(user)
                for url in (f"{GRILLES}?prestataire={self.hdf.pk}", une, f"{une}tarifs/"):
                    self.assertEqual(api.get(url).status_code, lit)
                # An empty body: allowed, it is refused for what it lacks, or done.
                for methode, url, permis in (
                    ("post", GRILLES, 400), ("patch", une, 400), ("post", TARIFS, 400),
                    ("patch", f"{TARIFS}{acte.pk}/", 200),
                ):  # fmt: skip
                    reponse = getattr(api, methode)(url, {}, format="json")
                    self.assertEqual(reponse.status_code, ecrit or permis, url)
                if ecrit:
                    for url in (f"{une}annuler/", f"{TARIFS}{acte.pk}/retirer/"):
                        self.assertEqual(api.post(url).status_code, ecrit, url)

    def test_no_put_nor_delete(self):  # A3
        api = self.api(self.social)
        for url in (f"{GRILLES}{self.janvier.pk}/", f"{TARIFS}{self.janvier.tarifs.first().pk}/"):
            for methode in ("put", "delete"):
                self.assertEqual(getattr(api, methode)(url, {}, format="json").status_code, 405)

    def test_versions_of_a_provider(self):
        remplacee = grille(self.hdf, JUILLET, [])
        grille(self.hdf, JUILLET, [ligne("C01", "25.00")], remplacer=True)
        grille(self.hdf, date(2099, 1, 1), [])
        grille(prestataire("X", "X"))
        api = self.api(self.drh)
        lues = api.get(f"{GRILLES}?prestataire={self.hdf.pk}").json()
        self.assertEqual(
            [(g["date_effet"], g["fin"], g["etat"], g["nombre"], g["en_vigueur"]) for g in lues],
            [("2099-01-01", None, "en_usage", 0, False),
             ("2026-07-01", "2098-12-31", "en_usage", 1, True),
             ("2026-07-01", None, "remplacee", 0, False),
             ("2026-01-01", "2026-06-30", "en_usage", 3, False)],
        )  # fmt: skip
        self.assertEqual(lues[2]["id"], remplacee.pk)
        self.assertEqual(api.get(GRILLES).status_code, 400)

    def test_acts_by_page_and_filters(self):
        api = self.api(self.drh)
        une = f"{GRILLES}{self.janvier.pk}/"
        categories = ["Consultations", "Imagerie", "Laboratoire"]
        self.assertEqual(api.get(une).json()["categories"], categories)

        def codes(params=""):
            corps = api.get(f"{une}tarifs/{params}").json()
            return corps["count"], [t["code"] for t in corps["results"]]

        self.assertEqual(codes(), (3, ["C01", "L01", "R01"]))
        self.assertEqual(codes("?q=glycemie"), (1, ["L01"]))
        self.assertEqual(codes("?q=r0"), (1, ["R01"]))
        self.assertEqual(codes("?categorie=Imagerie"), (1, ["R01"]))
        grande = grille(self.hdf, JUILLET, [ligne(f"A{i:03}", "1.00") for i in range(120)])
        une = f"{GRILLES}{grande.pk}/"
        total, page = codes("?page=3")
        self.assertEqual((total, len(page)), (120, 20))

    def test_create_change_and_cancel(self):
        api = self.api(self.social)
        corps = {"prestataire": self.hdf.pk, "date_effet": "2026-07-01", "depart": "copie"}
        reponse = api.post(GRILLES, corps, format="json")
        self.assertEqual((reponse.status_code, reponse.json()["nombre"]), (201, 3))
        reponse = api.post(GRILLES, corps, format="json")
        self.assertEqual(reponse.json(), {"date_effet": [GRILLE_EXISTE]})
        reponse = api.post(
            GRILLES, {**corps, "date_effet": "2026-01-01", "depart": "vide"}, format="json"
        )
        self.assertEqual(reponse.status_code, 400)
        avant = {**corps, "date_effet": "2025-01-01"}
        self.assertEqual(
            api.post(GRILLES, avant, format="json").json(), {"depart": [tarifs.RIEN_A_COPIER]}
        )
        reponse = api.post(GRILLES, {**avant, "depart": "vide"}, format="json")
        une = f"{GRILLES}{reponse.json()['id']}/"
        self.assertEqual(reponse.json()["nombre"], 0)
        reponse = api.patch(une, {"date_effet": "2025-02-01"}, format="json")
        self.assertEqual((reponse.json()["date_effet"], reponse.json()["fin"]),
                         ("2025-02-01", "2025-12-31"))  # fmt: skip
        self.assertEqual(api.post(f"{une}annuler/").json()["etat"], "annulee")
        self.assertEqual(api.post(f"{une}annuler/").json(), {"non_field_errors": [GRILLE_FIGEE]})

    def test_acts_by_hand(self):  # A5, A12
        api = self.api(self.social)
        corps = {"grille": self.janvier.pk, "code": "e01", "libelle": "Échographie",
                 "categorie": "imagerie", "prix": "60", "devise": "USD"}  # fmt: skip
        cree = api.post(TARIFS, corps, format="json")
        self.assertEqual(cree.status_code, 201, cree.content)
        self.assertEqual((cree.json()["code"], cree.json()["categorie"], cree.json()["prix"]),
                         ("E01", "Imagerie", "60.00"))  # fmt: skip
        self.assertEqual(api.post(TARIFS, corps, format="json").json(), {"code": [ACTE_EXISTE]})
        vide = {"grille": self.janvier.pk, "code": "", "libelle": "", "prix": None, "devise": None}
        self.assertEqual(
            api.post(TARIFS, vide, format="json").json(),
            {"code": ["Indiquez le code."], "libelle": ["Indiquez le libellé."],
             "prix": ["Indiquez le prix."], "devise": ["Choisissez la devise."]},
        )  # fmt: skip
        une = f"{TARIFS}{cree.json()['id']}/"
        self.assertEqual(api.patch(une, {"prix": "0"}, format="json").json(),
                         {"prix": [PRIX_POSITIF]})  # fmt: skip
        self.assertEqual(api.patch(une, {"prix": "61.5"}, format="json").json()["prix"], "61.50")
        self.assertEqual(api.post(f"{une}retirer/").status_code, 204)
        self.assertEqual(api.post(f"{une}retirer/").status_code, 404)
        self.assertTrue(Tarif.objects.get(pk=cree.json()["id"]).retire)
        self.assertEqual(api.post(TARIFS, corps, format="json").status_code, 201)
        acte = self.janvier.tarifs.filter(retire=False).first()
        tarifs.annuler(self.janvier, None)
        for reponse in (
            api.post(TARIFS, {**corps, "code": "E02"}, format="json"),
            api.patch(f"{TARIFS}{acte.pk}/", {"prix": "1"}, format="json"),
            api.post(f"{TARIFS}{acte.pk}/retirer/"),
        ):
            self.assertEqual(reponse.json(), {"non_field_errors": [GRILLE_FIGEE]})

    def test_audit(self):  # A13
        api = self.api(self.social)
        avant = EntreeAudit.objects.count()
        corps = {"prestataire": self.hdf.pk, "date_effet": "2026-07-01", "depart": "copie"}
        une = api.post(GRILLES, corps, format="json").json()
        entree = EntreeAudit.objects.latest("pk")
        self.assertEqual(EntreeAudit.objects.count(), avant + 1)
        self.assertEqual((entree.module, entree.auteur), ("social", self.social))
        self.assertIn(3, [c.get("apres") for c in entree.changements])
        acte = api.get(f"{GRILLES}{une['id']}/tarifs/").json()["results"][0]
        api.patch(f"{TARIFS}{acte['id']}/", {"prix": "26"}, format="json")
        api.post(f"{TARIFS}{acte['id']}/retirer/")
        self.assertEqual(EntreeAudit.objects.count(), avant + 3)

    def test_queries_do_not_grow(self):  # A14
        api = self.api(self.drh)
        petite = grille(self.hdf, JUILLET, [ligne("A", "1.00")])
        grande = grille(self.hdf, date(2026, 8, 1), [ligne(f"A{i}", "1.00") for i in range(60)])
        for suffixe in ("", "tarifs/"):
            with CaptureQueriesContext(connection) as avant:
                api.get(f"{GRILLES}{petite.pk}/{suffixe}")
            with self.assertNumQueries(len(avant)):
                api.get(f"{GRILLES}{grande.pk}/{suffixe}")
