"""The payslips and their header over the API (payslip B14, B16, P1 to P5,
specs/2026-12-16-payslip-pdf)."""

from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.roles import GROUPS
from apps.audit.models import EntreeAudit

from . import bulletin_pdf as pdf
from . import impression
from .models import EnTeteBulletin
from .test_bulletins import BulletinsBase
from .test_impression import EXEMPLE, fichier, image
from .test_prestation import NOV
from .testing import pages

URL = "/api/paie/bulletins/"
EN_TETES = "/api/paie/en-tetes/"
EDITEURS = {"Rémunération", "Chef de service — Rémunération"}
LECTEURS = {*EDITEURS, "Direction RH"}


class BulletinsApiTests(BulletinsBase):
    def test_the_files(self):
        """B16."""
        agent = self.engager()
        self.approuver(self.soumettre())
        client = self.api(self.agent_rem)
        for chemin, nom in (
            ("", "bulletins-2026-11.pdf"),
            (f"{agent.pk}/", f"bulletin-2026-11-{agent.matricule.replace('/', '-')}.pdf"),
        ):
            reponse = client.get(f"{URL}{chemin}?mois=2026-11")
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(reponse["Content-Type"], "application/pdf")
            self.assertEqual(reponse["Content-Disposition"], f'attachment; filename="{nom}"')
            self.assertEqual(reponse["Cache-Control"], "private, no-store")
            self.assertEqual(reponse["X-Content-Type-Options"], "nosniff")
            self.assertTrue(reponse.content.startswith(b"%PDF-"))

    def test_the_refusals(self):
        """B4, P4."""
        agent = self.engager()
        client = self.api(self.agent_rem)
        for chemin in ("", f"{agent.pk}/"):
            reponse = client.get(f"{URL}{chemin}?mois=2026-11")
            self.assertEqual(reponse.status_code, 400)
            self.assertEqual(reponse.json(), {"mois": [impression.PAS_ENCORE]})
        self.assertEqual(client.get(URL).status_code, 400)
        self.assertEqual(client.get(f"{URL}?mois=2031-01").status_code, 404)
        self.rejeter(self.soumettre())
        reponse = client.get(f"{URL}?mois=2026-11")
        self.assertEqual(reponse.json(), {"mois": [impression.REJETEE]})
        self.soumettre()
        self.assertEqual(client.get(f"{URL}999999/?mois=2026-11").status_code, 404)

    def test_who_prints(self):
        """P1, P3, P5."""
        agent = self.engager()
        self.soumettre()
        for groupe in GROUPS:
            client = self.api(self.compte(groupe))
            for chemin in ("", f"{agent.pk}/"):
                reponse = client.get(f"{URL}{chemin}?mois=2026-11")
                attendu = 200 if groupe in LECTEURS else 403
                self.assertEqual(reponse.status_code, attendu, (groupe, chemin))
        self.assertEqual(self.api().get(f"{URL}?mois=2026-11").status_code, 401)
        client = self.api(self.agent_rem)
        with CaptureQueriesContext(connection) as requetes:
            client.get(f"{URL}?mois=2026-11")
        self.assertFalse([q for q in requetes if not q["sql"].lstrip().startswith("SELECT")])
        for methode in (client.post, client.patch, client.delete):
            self.assertEqual(methode(f"{URL}?mois=2026-11").status_code, 405)


class EnTetesApiTests(BulletinsBase):
    def envoyer(self, client, methode="post", chemin="", **data):
        data = {"date_effet": "2026-01-01", "adresse": EXEMPLE, **data}
        return getattr(client, methode)(f"{EN_TETES}{chemin}", data, format="multipart")

    def test_add_correct_and_lock(self):
        client = self.api(self.agent_rem)
        reponse = self.envoyer(client, logo=fichier(image()))
        self.assertEqual(reponse.status_code, 201, reponse.content)
        corps = reponse.json()
        self.assertEqual(
            corps,
            {"id": corps["id"], "date_effet": "2026-01-01", "adresse": EXEMPLE, "logo": True,
             "correction_refusee": ""},
        )  # fmt: skip
        chemin = f"{corps['id']}/"
        reponse = self.envoyer(client, "patch", chemin, adresse="Corrigée", logo_arptc="true")
        self.assertEqual((reponse.status_code, reponse.json()["logo"]), (200, False))
        reponse = self.envoyer(client, adresse="", logo=SimpleUploadedFile("logo.png", b"non"))
        self.assertEqual(set(reponse.json()), {"date_effet", "adresse", "logo"})
        self.approuver(self.soumettre())
        self.assertIn("novembre 2026", client.get(EN_TETES).json()[0]["correction_refusee"])
        reponse = self.envoyer(client, "patch", chemin)
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("ne se corrige plus", reponse.json()["non_field_errors"][0])
        reponse = self.envoyer(client, date_effet="2026-11-30")
        self.assertIn("après le 30/11/2026", reponse.json()["date_effet"][0])
        self.assertEqual(client.delete(f"{EN_TETES}{chemin}").status_code, 405)

    def test_the_specimen(self):
        """B14."""
        client = self.api(self.agent_rem)
        logo = image(taille=(50, 40))
        version = self.envoyer(client, logo=fichier(logo)).json()["id"]
        avant = EntreeAudit.objects.count()
        for data in ({}, {"logo": fichier(image("JPEG"))}, {"version": version},
                     {"version": version, "logo_arptc": "true"}):  # fmt: skip
            reponse = self.envoyer(client, chemin="specimen/", adresse="Rue tapée", **data)
            self.assertEqual(reponse.status_code, 200)
            texte = pages(reponse.content)[0]
            self.assertIn(pdf.SPECIMEN, texte)
            self.assertIn("Rue tapée", texte)
        self.assertEqual((EnTeteBulletin.objects.count(), EntreeAudit.objects.count()), (1, avant))
        reponse = self.envoyer(client, chemin="specimen/", adresse="")
        self.assertEqual((reponse.status_code, set(reponse.json())), (400, {"adresse"}))

    def test_who_keeps_the_header(self):
        """P2, P3."""
        version = EnTeteBulletin.objects.create(date_effet=date(2025, 1, 1), adresse="A")
        for rang, groupe in enumerate(GROUPS, 1):
            client = self.api(self.compte(groupe))
            lecture = 200 if groupe in LECTEURS else 403
            self.assertEqual(client.get(EN_TETES).status_code, lecture, groupe)
            edite = groupe in EDITEURS
            jour = NOV.replace(day=rang).isoformat()
            for chemin, methode, attendu in (
                ("", "post", 201), ("specimen/", "post", 200), (f"{version.pk}/", "patch", 200),
            ):  # fmt: skip
                effet = "2025-01-01" if methode == "patch" else jour
                reponse = self.envoyer(client, methode, chemin, date_effet=effet)
                self.assertEqual(
                    reponse.status_code, attendu if edite else 403, (groupe, chemin, methode)
                )
        self.assertEqual(self.api().get(EN_TETES).status_code, 401)
        self.assertEqual(self.envoyer(self.api()).status_code, 401)
