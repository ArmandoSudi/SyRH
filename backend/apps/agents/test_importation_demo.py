"""The demo import files stay in step with the demo reference data (data import, group 6)."""

import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings

from .importation.import_ import importer
from .test_access import member


class DemoFilesTests(TestCase):
    @override_settings(DEBUG=True)
    def test_the_clean_file_checks_clean_and_the_other_does_not(self):
        call_command("create_demo_agents", stdout=StringIO())
        user = member("drh", "Direction RH")
        with tempfile.TemporaryDirectory() as dossier:
            call_command("fichiers_import_demo", sortie=dossier, stdout=StringIO())
            propre = importer(Path(dossier, "import-dossiers.xlsx").read_bytes(), user)
            erreurs = importer(Path(dossier, "import-dossiers-erreurs.xlsx").read_bytes(), user)
            call_command("fichiers_import_demo", sortie=dossier, agents=20, stdout=StringIO())
            volume = importer(Path(dossier, "import-20-agents.xlsx").read_bytes(), user)
        self.assertEqual(propre.erreurs, [])
        self.assertEqual(propre.comptes["agents"], 5)
        self.assertGreaterEqual(len(erreurs.erreurs), 8)
        self.assertEqual((volume.erreurs, volume.comptes["affectations"]), ([], 40))
