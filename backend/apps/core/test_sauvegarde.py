"""The backup and its restore test. The criteria A are those of
specs/2026-12-28-backups/validation.md."""

import shutil
import stat
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import skipUnless

from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.referentiels.test_access import member

from . import sauvegarde
from .sauvegarde import SauvegardeEchouee
from .storage import fernet

OUTILS = all(shutil.which(o) for o in ("pg_dump", "pg_restore", "gpg", "rsync"))
FAITE = {"ok": True, "erreur": "", "fichier": "x"}


class Base(TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp(prefix="syrh-sauvegarde-"))
        self.addCleanup(shutil.rmtree, self.racine)
        phrase = self.racine / "phrase"
        phrase.write_text("une phrase d'essai\n")
        self.documents = self.racine / "originaux"
        self.documents.mkdir()
        self.dossier = self.racine / "sauvegardes"
        self.ailleurs = self.racine / "ailleurs"
        self.ailleurs.mkdir()
        reglages = override_settings(
            SYRH_SAUVEGARDE_DOSSIER=str(self.dossier),
            SYRH_SAUVEGARDE_PHRASE=str(phrase),
            SYRH_SAUVEGARDE_DISTANTE=str(self.ailleurs),
            SYRH_DOCUMENT_ROOT=self.documents,
        )
        reglages.enable()
        self.addCleanup(reglages.disable)


@skipUnless(OUTILS, "pg_dump, pg_restore, gpg et rsync sont nécessaires")
class SauvegardeTests(Base):
    def test_a_backup_restores(self):  # A1, A2
        (self.documents / "2026").mkdir()
        (self.documents / "2026" / "a.enc").write_bytes(fernet().encrypt(b"acte"))
        faite = sauvegarde.sauvegarder()
        self.assertTrue(faite["copie"]["ok"], faite)
        (fichier,) = sauvegarde.fichiers(self.dossier)
        self.assertEqual(stat.S_IMODE(fichier.stat().st_mode), 0o600)
        self.assertNotIn(b"PGDMP", fichier.read_bytes()[:200])
        fait = sauvegarde.essayer(str(self.ailleurs))
        self.assertEqual((fait["ok"], fait["fichier"]), (True, fichier.name))
        self.assertEqual(fait["tables"], len(connection.introspection.table_names()))
        self.assertGreater(fait["lignes"], Group.objects.count())
        self.assertTrue((self.ailleurs / "documents" / "2026" / "a.enc").is_file())
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM pg_database WHERE datname LIKE %s",
                           [f"{connection.settings_dict['NAME']}_essai%"])  # fmt: skip
            self.assertEqual(cursor.fetchone(), (0,))
        self.assertEqual(sauvegarde.problemes(), [])

    def test_a_failure_leaves_nothing(self):  # A3
        with override_settings(SYRH_SAUVEGARDE_PHRASE=str(self.racine / "absente")):
            with self.assertRaises(CommandError):
                call_command("sauvegarder")
        self.assertEqual(list((self.dossier / "base").iterdir()), [])
        self.assertIn("échoué", sauvegarde.problemes()[0])
        with self.assertRaisesMessage(SauvegardeEchouee, "Aucune sauvegarde"):
            sauvegarde.essayer()
        sauvegarde.sauvegarder()
        (self.racine / "phrase").write_text("une autre")
        with self.assertRaisesMessage(SauvegardeEchouee, "gpg"):
            sauvegarde.essayer()
        self.assertFalse(sauvegarde.lire_etat()["essai"]["ok"])

    def test_a_copy_that_fails(self):  # A5
        with override_settings(SYRH_SAUVEGARDE_DISTANTE="/absent/du/tout"):
            faite = sauvegarde.sauvegarder()
        self.assertEqual((faite["ok"], faite["copie"]["ok"]), (True, False))
        self.assertIn("rsync", faite["copie"]["erreur"])
        with override_settings(SYRH_SAUVEGARDE_DISTANTE=""):
            self.assertIn("Aucune copie", sauvegarde.sauvegarder()["copie"]["erreur"])


class RegleTests(Base):
    def test_what_is_kept(self):  # A4
        (self.dossier / "base").mkdir(parents=True)
        jour = timezone.localtime().replace(year=2026, month=12, day=28, hour=1)
        for n in range(500):
            nom = f"syrh-{(jour - timedelta(days=n)).strftime(sauvegarde.FORMAT)}"
            (self.dossier / "base" / f"{nom}{sauvegarde.SUFFIXE}").touch()
        sauvegarde.oublier()
        gardes = [f.name[5:13] for f in sauvegarde.fichiers(self.dossier)]
        self.assertEqual(gardes[:3], ["20260101", "20260201", "20260301"])
        self.assertEqual(gardes[-30:][0], "20261129")
        self.assertEqual(len(gardes), 41)  # 1 December is in the last thirty days

    def test_the_documents(self):  # A6
        for nom, contenu in (("bon", fernet().encrypt(b"x")), ("abime", b"x")):
            (self.documents / nom).write_bytes(contenu)
        sauvegarde.controler_documents(["bon"], self.documents)
        with self.assertRaisesMessage(SauvegardeEchouee, "abime ne se déchiffre pas"):
            sauvegarde.controler_documents(["bon", "abime"], self.documents)
        with self.assertRaisesMessage(SauvegardeEchouee, "1 document(s) absent(s), dont perdu"):
            sauvegarde.controler_documents(["bon", "perdu"], self.documents)
        self.assertIn(("agents_document", "fichier"), sauvegarde.colonnes_de_fichiers())

    def noter(self, heures=1, jours=1, **autres):
        self.dossier.mkdir(exist_ok=True)
        maintenant = timezone.now()
        faite = FAITE | {"debut": (maintenant - timedelta(hours=heures)).isoformat(),
                         "copie": {"ok": True, "erreur": ""}}  # fmt: skip
        essai = FAITE | {"debut": (maintenant - timedelta(days=jours)).isoformat()}
        sauvegarde._noter(**{"sauvegarde": faite, "reussie": faite, "essai": essai} | autres)

    def test_the_administrator_is_told(self):  # A7
        admin = member("admin", "Administrateur système")
        admin.email = "admin@syrh.example"
        admin.save()
        autre = member("rh", "Direction RH")
        autre.email = "rh@syrh.example"
        autre.save()
        self.noter()
        call_command("verifier_sauvegarde", verbosity=0, stdout=open("/dev/null", "w"))
        self.assertEqual(mail.outbox, [])
        for valeurs, dit in (({"heures": 27}, "26 heures"), ({"jours": 101}, "100 jours"),
                             ({"essai": None}, "jamais été essayée")):  # fmt: skip
            self.noter(**valeurs)
            with self.assertRaises(CommandError):
                call_command("verifier_sauvegarde")
            self.assertIn(dit, mail.outbox[-1].body)
        self.assertEqual(mail.outbox[-1].to, ["admin@syrh.example"])
        with override_settings(SYRH_SAUVEGARDE_DOSSIER=""):
            self.assertEqual(sauvegarde.problemes(), [sauvegarde.NON_CONFIGUREE])

    def test_who_reads_the_state(self):  # A8
        self.noter()
        client = APIClient()
        client.force_authenticate(member("rh", "Direction RH"))
        self.assertEqual(client.get("/api/sauvegarde/").status_code, 403)
        client.force_authenticate(member("admin", "Administrateur système"))
        lu = client.get("/api/sauvegarde/").json()
        self.assertEqual((lu["sauvegarde"]["ok"], lu["problemes"]), (True, []))
        with override_settings(SYRH_SAUVEGARDE_DOSSIER=""):
            self.assertIsNone(client.get("/api/sauvegarde/").json()["sauvegarde"])
