"""Checking and importing a filled template. See specs/2026-11-29-data-import (D5 to D9)."""

import time
from datetime import date

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from .importation.import_ import AGENT_ABSENT, AGENT_REFUSE, CODE_INCONNU, DOUBLON, importer
from .importation.lecture import OBLIGATOIRE
from .importation.testing import classeur, referentiels
from .models import EPOUX_EXCLU, MATRICULE_TAKEN, Agent, Contrat
from .test_access import member


def agent(matricule, nom="Kabila", sexe="M", naissance="14/06/1985", **contact):
    row = [matricule, nom, "", "Joseph", sexe, naissance, "Kinshasa", ""]
    if contact:
        row += [contact.get("adresse", ""), "", contact.get("ville", ""),
                contact.get("telephone", "")]  # fmt: skip
    return row


def dossier(matricule, debut="01/03/2015"):
    """A full file: contract, assignment, classification."""
    return {
        "Contrats": [[matricule, "CDI", debut, None, None]],
        "Affectations": [[matricule, debut, "DRH-CAR", "ATB"]],
        "Classements": [[matricule, debut, "AT2", 1]],
    }


def fusion(*parts):
    out: dict[str, list] = {}
    for part in parts:
        for sheet, rows in part.items():
            out.setdefault(sheet, []).extend(rows)
    return out


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        referentiels()
        cls.user = member("drh", "Direction RH")

    def erreurs(self, resultat):
        return [(e.feuille, e.ligne, e.colonne, e.message) for e in resultat.erreurs]


class DryRunTests(Base):
    def test_a_clean_file_counts_and_saves_nothing(self):
        contenu = classeur(fusion(
            {"Agents": [agent("AR/0001/15", adresse="Av. 1", ville="Kinshasa",
                              telephone="+243 81 000 0001"),
                        agent("AR/0002/16", nom="Nsimba", sexe="F")],
             "Épouses": [["AR/0001/15", "Mbuyi", "", "Marie", "12/03/1988", "Kananga",
                          "21/07/2012"]],
             "Enfants": [["AR/0002/16", "Nsimba", "", "Paul", "M", "02/02/2018", "Matadi"]]},
            dossier("AR/0001/15"), dossier("AR/0002/16", "01/02/2016"),
        ))  # fmt: skip
        resultat = importer(contenu, self.user)
        self.assertEqual(resultat.erreurs, [])
        self.assertEqual(resultat.comptes, {
            "agents": 2, "coordonnees": 1, "contrats": 2, "affectations": 2, "classements": 2,
            "conjoints": 1, "enfants": 1,
        })  # fmt: skip
        self.assertFalse(resultat.enregistre)
        self.assertFalse(Agent.objects.exists())

    def test_matricules(self):
        Agent.objects.create(matricule="AR/0009/10", nom="Ancien", sexe="M",
                             date_naissance=date(1970, 1, 1), lieu_naissance="Boma")  # fmt: skip
        contenu = classeur({
            "Agents": [agent("AR/0001/15"), agent("AR/0001/15", nom="Autre"),
                       agent("AR/0009/10")],
            "Contrats": [["AR/0404/15", "CDI", "01/03/2015", None, None]],
        })  # fmt: skip
        self.assertEqual(self.erreurs(importer(contenu, self.user)), [
            ("Agents", 3, "Matricule", DOUBLON.format(ligne=2)),
            ("Agents", 4, "Matricule", MATRICULE_TAKEN),
            ("Contrats", 2, "Matricule", AGENT_ABSENT),
        ])  # fmt: skip

    def test_model_rules_and_codes_on_their_columns(self):
        contenu = classeur({
            "Agents": [agent("AR/0001/15"), agent("AR/0002/15", nom="Nsimba", sexe="F"),
                       agent("AR/0003/15", nom="", naissance="2099-01-01")],
            "Contrats": [["AR/0001/15", "XYZ", "01/03/2015", None, None]],
            "Affectations": [["AR/0001/15", "01/03/2014", "DRH-CAR", "ATB"]],
            "Épouses": [["AR/0002/15", "Mbuyi", "", "", "12/03/1988", "Kananga", "21/07/2012"]],
            "Enfants": [["AR/0003/15", "X", "", "", "M", "02/02/2018", "Matadi"]],
        })  # fmt: skip
        erreurs = self.erreurs(importer(contenu, self.user))
        self.assertIn(("Agents", 4, "Nom", OBLIGATOIRE), erreurs)
        self.assertIn(("Contrats", 2, "Type de contrat (code)", CODE_INCONNU.format(code="XYZ")),
                      erreurs)  # fmt: skip
        self.assertTrue(any(e[:2] == ("Affectations", 2) for e in erreurs))  # no contract then
        self.assertIn(("Épouses", 2, "Matricule de l'agent", EPOUX_EXCLU), erreurs)
        refuse = [e for e in erreurs if e[0] == "Enfants"]
        self.assertEqual(refuse, [("Enfants", 2, "", AGENT_REFUSE.format(matricule="AR/0003/15",
                                                                         ligne=4))])  # fmt: skip

    def test_history_in_date_order_whatever_the_file_order(self):
        contenu = classeur({
            "Agents": [agent("AR/0001/15")],
            "Contrats": [["AR/0001/15", "CDD", "01/03/2016", "28/02/2017", None],
                         ["AR/0001/15", "CDD", "01/03/2015", "29/02/2016", None]],
        })  # fmt: skip
        self.assertEqual(importer(contenu, self.user).erreurs, [])


class VolumeTests(Base):
    def test_500_agents_with_history_in_linear_queries(self):
        def fichier(n):
            parts = [{"Agents": [agent(f"AR/{i:04d}/15", nom=f"Agent{i}") for i in range(n)]}]
            parts += [dossier(f"AR/{i:04d}/15") for i in range(n)]
            return classeur(fusion(*parts))

        def queries(n):
            with CaptureQueriesContext(connection) as ctx:
                resultat = importer(fichier(n), self.user)
            self.assertEqual(resultat.erreurs, [])
            return len(ctx)

        par_agent = (queries(20) - queries(10)) / 10
        debut = time.monotonic()
        total = queries(500)
        self.assertLess(time.monotonic() - debut, 60)
        self.assertLessEqual(total, queries(10) + par_agent * 490 + 10)
        self.assertFalse(Contrat.objects.exists())
