"""Public holidays and the annual leave parameters. See specs/2026-12-07-annual-leave."""

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.audit.models import EntreeAudit

from .models import FERIE_DATE_INVALIDE, FERIE_EN_DOUBLE, Cle, JourFerie, Parametre
from .test_edition import EditionTestCase

D2015 = date(2015, 1, 1)
URL = "/api/referentiels/jours-feries/"


def ferie(jour, mois, nom="Férié", annee=None, *, debut=D2015, fin=None):
    return JourFerie.objects.create(jour=jour, mois=mois, nom=nom, annee=annee,
                                    date_ouverture=debut, date_fermeture=fin)  # fmt: skip


def mine(row):
    return JourFerie.objects.filter(pk=row.pk)


class SeedTests(TestCase):
    """D2, D5, D6: the migration's holidays and parameter values."""

    def test_the_drc_holidays_are_seeded(self):
        self.assertEqual(JourFerie.objects.count(), 11)
        juin = JourFerie.objects.get(jour=30, mois=6)
        self.assertEqual((juin.nom, juin.annee, juin.date_ouverture),
                         ("Indépendance", None, D2015))  # fmt: skip
        self.assertEqual(JourFerie.objects.get(jour=6, mois=4).date_ouverture, date(2023, 1, 1))

    def test_the_leave_parameters_are_seeded(self):
        self.assertEqual(Parametre.valeur_au(Cle.JOURS_CONGE_MOIS, date(2016, 3, 1)), 1)
        self.assertEqual(Parametre.valeur_au(Cle.ANCIENNETE_CONGE, date(2016, 3, 1)), 5)


class JourFerieTests(TestCase):
    """D1, D3: a holiday's dates and rules."""

    # Days the seed leaves free; each test reads its own rows only.

    def test_recurring_holiday_falls_every_year(self):
        row = ferie(15, 3, "Fête")
        self.assertEqual(mine(row).dates(date(2024, 1, 1), date(2026, 12, 31)),
                         {date(2024, 3, 15), date(2025, 3, 15), date(2026, 3, 15)})  # fmt: skip

    def test_one_off_holiday_falls_on_its_year_only(self):
        row = ferie(13, 4, "Deuil national", 2026)
        self.assertEqual(mine(row).dates(date(2025, 1, 1), date(2027, 12, 31)),
                         {date(2026, 4, 13)})  # fmt: skip

    def test_a_holiday_counts_only_while_open(self):
        row = ferie(7, 4, "Temporaire", debut=date(2023, 1, 1), fin=date(2026, 1, 1))
        self.assertEqual(mine(row).dates(date(2022, 1, 1), date(2027, 12, 31)),
                         {date(2023, 4, 7), date(2024, 4, 7), date(2025, 4, 7)})  # fmt: skip

    def test_29_february_only_in_leap_years(self):
        row = ferie(29, 2)
        self.assertEqual(mine(row).dates(date(2023, 1, 1), date(2024, 12, 31)),
                         {date(2024, 2, 29)})  # fmt: skip

    def test_a_day_the_month_lacks_is_refused_on_its_field(self):
        for jour, mois, annee in ((31, 4, None), (30, 2, None), (29, 2, 2027)):
            with self.subTest((jour, mois, annee)):
                row = JourFerie(jour=jour, mois=mois, annee=annee, nom="X", date_ouverture=D2015)
                with self.assertRaises(ValidationError) as ctx:
                    row.full_clean()
                self.assertEqual(ctx.exception.message_dict["jour"], [FERIE_DATE_INVALIDE])

    def test_two_holidays_on_the_same_day_are_refused(self):
        ferie(15, 3)
        for annee in (None, 2026):
            with self.subTest(annee), self.assertRaises(ValidationError) as ctx:
                ferie(15, 3, "Autre", annee)
            self.assertEqual(ctx.exception.message_dict["jour"], [FERIE_EN_DOUBLE])

    def test_successive_periods_and_different_years_are_accepted(self):
        ferie(13, 4, "A", 2026)
        ferie(13, 4, "B", 2027)
        ferie(15, 3, "Ancien", fin=date(2020, 1, 1))
        ferie(15, 3, "Nouveau", debut=date(2020, 1, 1))
        self.assertEqual(JourFerie.objects.filter(mois__in=[3, 4], jour__in=[13, 15]).count(), 4)

    def test_label_and_no_delete(self):
        row = ferie(15, 5, "Fête")
        self.assertEqual(str(row), "Fête (15 mai)")
        self.assertEqual(str(ferie(13, 4, "Deuil", 2026)), "Deuil (13 avril 2026)")
        self.assertNotIn("delete", JourFerie._meta.default_permissions)


class JourFerieApiTests(EditionTestCase):
    """D1, D13: read by Référentiels readers, edited by the reference editors, audited."""

    def test_list_at_a_date(self):
        rows = self.client_for(self.carriere).get(f"{URL}?date=2020-06-01").json()
        self.assertEqual(len(rows), 9)  # the two holidays of 2023 are not open yet
        self.assertEqual(rows[0]["nom"], "Nouvel an")
        self.assertEqual(rows[0]["mois_libelle"], "janvier")

    def test_editor_adds_a_one_off_holiday_audited(self):
        response = self.client_for(self.carriere).post(URL, {
            "nom": "Deuil national", "jour": 13, "mois": 4, "annee": 2026,
            "date_ouverture": "2026-01-01",
        }, format="json")  # fmt: skip
        self.assertEqual(response.status_code, 201, response.json())
        entry = EntreeAudit.objects.filter(objet_libelle__startswith="Deuil national").get()
        self.assertEqual(entry.auteur, self.carriere)

    def test_duplicate_is_refused_in_french(self):
        response = self.client_for(self.carriere).post(URL, {
            "nom": "Autre", "jour": 30, "mois": 6, "date_ouverture": "2026-01-01",
        }, format="json")  # fmt: skip
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["jour"], [FERIE_EN_DOUBLE])

    def test_others_read_but_cannot_write(self):
        self.assertEqual(self.client_for(self.remuneration).get(URL).status_code, 200)
        response = self.client_for(self.remuneration).post(URL, {
            "nom": "X", "jour": 2, "mois": 3, "date_ouverture": "2026-01-01",
        }, format="json")  # fmt: skip
        self.assertEqual(response.status_code, 403)
        row = JourFerie.objects.get(jour=25, mois=12)
        self.assertEqual(self.client_for(self.carriere).delete(f"{URL}{row.pk}/").status_code, 405)
