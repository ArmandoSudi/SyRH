"""Saving an import and its journal. See specs/2026-11-29-data-import (D8, D9, D11, D14)."""

from datetime import date

from django.test import TestCase

from apps.audit.models import EntreeAudit

from .durees import anciennete_au
from .engagement import matricule_suivant
from .importation.import_ import DEJA_IMPORTE, importer
from .importation.lecture import FichierInvalide
from .importation.testing import classeur, referentiels
from .models import Agent, Conjoint, ImportDossiers, StatutAgent
from .test_access import member
from .test_importation import agent, dossier, fusion

TODAY = date.today()


class EnregistrementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        referentiels()
        cls.user = member("drh", "Direction RH")

    def fichier(self, *extra):
        return classeur(fusion(
            {"Agents": [agent("AR/0007/15")],
             "Épouses": [["AR/0007/15", "Mbuyi", "", "Marie", "12/03/1988", "Kananga",
                          "21/07/2012"]],
             "Enfants": [["AR/0007/15", "Kabila", "", "Sarah", "F", "22/09/2014", "Kinshasa"]]},
            dossier("AR/0007/15"), *extra,
        ))  # fmt: skip

    def test_everything_saved_validated_and_audited(self):
        resultat = importer(self.fichier(), self.user, verifier=False, nom_fichier="dossiers.xlsx")
        self.assertTrue(resultat.enregistre)
        imported = Agent.objects.get(matricule="AR/0007/15")
        self.assertEqual(imported.statut_au(TODAY), StatutAgent.ACTIF)
        self.assertIsNotNone(anciennete_au(imported, TODAY))
        self.assertEqual(imported.conjoint_a_charge(TODAY).nom, "Mbuyi")
        self.assertEqual([e.prenom for e in imported.enfants_a_charge(TODAY)], ["Sarah"])
        self.assertIsNone(imported.contrats.get().operation)
        entry = EntreeAudit.objects.get(table__model="agent", objet_id=imported.pk)
        self.assertEqual(entry.auteur, self.user)
        journal = ImportDossiers.objects.get()
        self.assertEqual((journal.nom_fichier, journal.cree_par, journal.comptes["agents"]),
                         ("dossiers.xlsx", self.user, 1))  # fmt: skip

    def test_nothing_saved_when_one_row_is_wrong(self):
        broken = {"Enfants": [["AR/0007/15", "Kabila", "", "Paul", "X", "01/01/2016", "Kinshasa"]]}
        resultat = importer(self.fichier(broken), self.user, verifier=False)
        self.assertFalse(resultat.enregistre)
        self.assertEqual(len(resultat.erreurs), 1)
        self.assertFalse(Agent.objects.exists())
        self.assertFalse(Conjoint.objects.exists())
        self.assertFalse(ImportDossiers.objects.exists())

    def test_the_same_file_twice_is_refused(self):
        contenu = self.fichier()
        importer(contenu, self.user, verifier=False)
        message = DEJA_IMPORTE.format(jour=TODAY.strftime("%d/%m/%Y"), auteur="drh")
        for verifier in (True, False):
            with self.assertRaisesMessage(FichierInvalide, message):
                importer(contenu, self.user, verifier=verifier)

    def test_the_next_matricule_follows_the_imported_ones(self):
        importer(self.fichier(), self.user, verifier=False)
        self.assertEqual(matricule_suivant(2026), "AR/0008/26")
