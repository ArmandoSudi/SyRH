"""The import template and its reading. See specs/2026-11-29-data-import (D1 to D4, D10)."""

from datetime import date, datetime
from io import BytesIO

from django.test import TestCase
from openpyxl import load_workbook

from .importation.colonnes import FEUILLES
from .importation.lecture import (
    COLONNE_MANQUANTE,
    DATE_INVALIDE,
    FEUILLE_MANQUANTE,
    OBLIGATOIRE,
    PAS_XLSX,
    SEXE_INVALIDE,
    TROP_DE_LIGNES,
    TROP_GROS,
    FichierInvalide,
    lire,
)
from .importation.modele import modele
from .importation.testing import classeur, referentiels

AGENT = ["AR/0001/15", "Kabila", "", "Joseph", "M", "14/06/1985", "Kinshasa"]


class ModeleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        referentiels()

    def test_sheets_headers_example_and_codes(self):
        wb = load_workbook(BytesIO(modele(date(2026, 11, 29))))
        self.assertEqual(wb.sheetnames, [f.nom for f in FEUILLES] + ["Codes"])
        for feuille in FEUILLES:
            ws = wb[feuille.nom]
            self.assertEqual([c.value for c in ws[1]], feuille.titres)
            self.assertEqual(ws["A2"].value, "EXEMPLE")
            self.assertTrue(ws["A2"].font.italic)
        codes = {c.value for row in wb["Codes"].iter_rows() for c in row}
        self.assertTrue({"CDI", "CDD", "DRH", "DRH-CAR", "ATB", "AT2", "Service"} <= codes)

    def test_reading_the_template_back_gives_no_row(self):
        rows = lire(modele(date(2026, 11, 29)))
        self.assertEqual(set(rows), {f.nom for f in FEUILLES})
        self.assertTrue(all(lignes == [] for lignes in rows.values()))


class LectureTests(TestCase):
    def test_values_read_and_normalised(self):
        rows = lire(classeur({
            "Agents": [
                [" ar/0001/15 ", "  Kabila ", None, "Joseph", "masculin", "14/06/1985", "Kinshasa"],
                [],
                ["AR/0002/15", "Nsimba", "", "", "f", datetime(1990, 1, 2), "Matadi"],
            ],
            "Classements": [["AR/0001/15", "1.3.2015", " at 2 ", 2.0]],
        }))  # fmt: skip
        premier, second = rows["Agents"]
        self.assertEqual((premier.numero, second.numero), (2, 4))  # the empty row is skipped
        self.assertEqual(premier.valeurs["matricule"], "AR/0001/15")
        self.assertEqual((premier.valeurs["nom"], premier.valeurs["sexe"]), ("Kabila", "M"))
        self.assertEqual(premier.valeurs["date_naissance"], date(1985, 6, 14))
        self.assertEqual((second.valeurs["sexe"], second.valeurs["date_naissance"]),
                         ("F", date(1990, 1, 2)))  # fmt: skip
        self.assertEqual(premier.erreurs, {})
        classement = rows["Classements"][0].valeurs
        self.assertEqual((classement["grade"], classement["echelon"], classement["date_effet"]),
                         ("AT2", 2, date(2015, 3, 1)))  # fmt: skip

    def test_cell_errors(self):
        rows = lire(classeur({"Agents": [
            ["AR/0001/15", "", "", "", "X", "31/02/1985", "Kinshasa"],
            ["EXEMPLE", "ignored"],
        ]}))  # fmt: skip
        [ligne] = rows["Agents"]
        self.assertEqual(ligne.erreurs, {"Nom": OBLIGATOIRE, "Sexe": SEXE_INVALIDE,
                                         "Date de naissance": DATE_INVALIDE})  # fmt: skip

    def test_refused_files(self):
        cases = [
            (b"not a workbook", PAS_XLSX),
            (b"x" * (5 * 1024 * 1024 + 1), TROP_GROS),
            (classeur(sans=["Enfants"]), FEUILLE_MANQUANTE.format(feuille="Enfants")),
            (classeur(entetes={"Contrats": ["Matricule", "Type de contrat (code)"]}),
             COLONNE_MANQUANTE.format(colonne="Date de début", feuille="Contrats")),
            (classeur({"Agents": [AGENT] * 5001}),
             TROP_DE_LIGNES.format(feuille="Agents", n=5000)),
        ]  # fmt: skip
        for contenu, message in cases:
            with self.subTest(message=message), self.assertRaisesMessage(FichierInvalide, message):
                lire(contenu)
