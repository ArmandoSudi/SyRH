"""The import API. See specs/2026-11-29-data-import (D12, D15)."""

from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from openpyxl import load_workbook
from rest_framework.test import APIClient

from .importation.testing import classeur, referentiels
from .models import Agent
from .test_access import member
from .test_importation import agent, dossier, fusion

URL = "/api/agents/import/"


def upload(contenu, name="dossiers.xlsx"):
    return SimpleUploadedFile(name, contenu, content_type="application/octet-stream")


class ImportApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        referentiels()
        cls.drh = member("drh", "Direction RH")

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def bon(self):
        return classeur(fusion({"Agents": [agent("AR/0001/15")]}, dossier("AR/0001/15")))

    def test_the_template_downloads(self):
        response = self.api(self.drh).get(f"{URL}modele/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("modele-import-dossiers.xlsx", response["Content-Disposition"])
        self.assertIn("Agents", load_workbook(BytesIO(response.content)).sheetnames)

    def test_dry_run_then_import(self):
        contenu = self.bon()
        dry = self.api(self.drh).post(f"{URL}verifier/", {"fichier": upload(contenu)},
                                      format="multipart")  # fmt: skip
        self.assertEqual(dry.status_code, 200)
        self.assertEqual((dry.json()["comptes"]["agents"], dry.json()["enregistre"]), (1, False))
        self.assertFalse(Agent.objects.exists())
        done = self.api(self.drh).post(URL, {"fichier": upload(contenu)}, format="multipart")
        self.assertEqual(done.status_code, 201, done.json())
        self.assertTrue(done.json()["enregistre"])
        self.assertTrue(Agent.objects.filter(matricule="AR/0001/15").exists())
        history = self.api(self.drh).get(f"{URL}historique/").json()
        self.assertEqual((history[0]["nom_fichier"], history[0]["auteur"]),
                         ("dossiers.xlsx", "drh"))  # fmt: skip
        again = self.api(self.drh).post(f"{URL}verifier/", {"fichier": upload(contenu)},
                                        format="multipart")  # fmt: skip
        self.assertEqual(again.status_code, 400)
        self.assertIn("déjà été importé", again.json()["fichier"][0])

    def test_errors_and_refused_files(self):
        broken = classeur({"Agents": [agent("AR/0001/15", sexe="X")]})
        response = self.api(self.drh).post(URL, {"fichier": upload(broken)}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["erreurs"][0]["colonne"], "Sexe")
        bad = self.api(self.drh).post(f"{URL}verifier/", {"fichier": upload(b"nope")},
                                      format="multipart")  # fmt: skip
        self.assertIn("pas un classeur Excel", bad.json()["fichier"][0])
        missing = self.api(self.drh).post(f"{URL}verifier/", {}, format="multipart")
        self.assertEqual(missing.json()["fichier"], ["Choisissez le fichier à importer."])

    def test_the_direction_rh_only(self):
        for name in ("Gestion de carrière", "Administration du personnel", "Social"):
            user = member(f"u-{name}", name)
            with self.subTest(name):
                self.assertEqual(self.api(user).get(f"{URL}modele/").status_code, 403)
                posted = self.api(user).post(URL, {"fichier": upload(self.bon())},
                                             format="multipart")  # fmt: skip
                self.assertEqual(posted.status_code, 403)
                self.assertEqual(self.api(user).get(f"{URL}historique/").status_code, 403)
