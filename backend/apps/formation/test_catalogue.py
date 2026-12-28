"""The catalogue. The criteria A are those of specs/2026-12-28-training-catalogue/validation.md."""

from io import StringIO

from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.test_access import member

from .models import HEURES_BORNES, INTITULE_PRIS, ORGANISME_EXISTE, Formation, Organisme

CATALOGUE = "/api/formation/catalogue/"
ORGANISMES = "/api/formation/organismes/"
EXCEL = {"intitule": "Excel avancé", "domaine": "Informatique"}
INSTITUT = {"nom": "Institut du Fleuve", "type": "public", "ville": "Kinshasa", "pays": "RD Congo"}


class CatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.formation = member("formation", "Formation")
        cls.chef = member("chef", "Chef de service — Formation")
        cls.direction = member("direction", "Direction RH")

    def api(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.formation)
        return client

    def poster(self, url, corps, user=None):
        return self.api(user).post(url, corps, format="json")

    def test_a_training(self):  # A1, A6
        self.assertEqual(set(self.poster(CATALOGUE, {}).json()), {"intitule", "domaine"})
        for heures in (0, 5001, 40000):
            lue = self.poster(CATALOGUE, EXCEL | {"duree_heures": heures})
            self.assertEqual((lue.status_code, HEURES_BORNES in str(lue.json())), (400, True))
        lue = self.poster(CATALOGUE, EXCEL | {"intitule": " Excel  avancé ", "duree_heures": 21})
        self.assertEqual((lue.status_code, lue.json()["intitule"]), (201, "Excel avancé"))
        entree = EntreeAudit.objects.get(table__model="formation")
        self.assertEqual((entree.module, entree.auteur), ("formation", self.formation))

    def test_the_first_spelling_of_a_field(self):  # A2
        self.poster(CATALOGUE, EXCEL)
        lue = self.poster(CATALOGUE, {"intitule": "Réseaux", "domaine": "INFORMATIQUE"})
        self.assertEqual(lue.json()["domaine"], "Informatique")
        seule = Formation.objects.create(intitule="Droit", domaine="droit")
        lue = self.api().patch(f"{CATALOGUE}{seule.pk}/", {"domaine": "Droit"}, format="json")
        self.assertEqual(lue.json()["domaine"], "Droit")

    def test_no_doubles(self):  # A3
        self.poster(CATALOGUE, EXCEL)
        self.poster(ORGANISMES, INSTITUT)
        for url, corps, message in (
            (CATALOGUE, EXCEL | {"intitule": "EXCEL avancé"}, INTITULE_PRIS),
            (ORGANISMES, INSTITUT | {"nom": "institut du fleuve"}, ORGANISME_EXISTE),
        ):
            lue = self.poster(url, corps)
            self.assertEqual((lue.status_code, message in str(lue.json())), (400, True))
        self.assertEqual(self.poster(ORGANISMES, INSTITUT | {"ville": "Matadi"}).status_code, 201)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Formation.objects.create(**EXCEL | {"intitule": "excel avancé"})

    def test_taken_out_and_back(self):  # A4
        pk = self.poster(CATALOGUE, EXCEL).json()["id"]
        for actif in (False, True):
            self.api().patch(f"{CATALOGUE}{pk}/", {"actif": actif}, format="json")
            self.assertEqual([f["actif"] for f in self.api().get(CATALOGUE).json()], [actif])
        self.assertEqual(self.api().delete(f"{CATALOGUE}{pk}/").status_code, 405)
        with self.assertRaises(Exception):  # noqa: B017
            Formation.objects.get().delete()

    def test_an_organisation(self):
        self.assertEqual(set(self.poster(ORGANISMES, {}).json()), {"nom", "type", "ville"})
        lue = self.poster(ORGANISMES, INSTITUT | {"telephone": "abc"})
        self.assertEqual(set(lue.json()), {"telephone"})
        corps = INSTITUT | {"courriel": "A@B.example"}
        self.assertEqual(self.poster(ORGANISMES, corps).json()["courriel"], "a@b.example")

    def test_rights(self):  # A5
        pk = self.poster(CATALOGUE, EXCEL, self.chef).json()["id"]
        for user, lit, ecrit in ((self.direction, 200, 403),
                                 (member("s", "Social"), 403, 403),
                                 (member("c", "Gestion de carrière"), 403, 403)):  # fmt: skip
            for url in (CATALOGUE, ORGANISMES):
                self.assertEqual(self.api(user).get(url).status_code, lit)
                self.assertEqual(self.poster(url, {}, user).status_code, ecrit)
            lue = self.api(user).patch(f"{CATALOGUE}{pk}/", {"actif": False}, format="json")
            self.assertEqual(lue.status_code, ecrit)

    @override_settings(DEBUG=True)
    def test_demo(self):
        for _ in range(2):
            call_command("create_demo_formations", stdout=StringIO())
            self.assertEqual((Formation.objects.count(), Organisme.objects.count()), (7, 4))
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("create_demo_formations", stdout=StringIO())
