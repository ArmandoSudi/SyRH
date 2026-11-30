"""Age and seniority (agent summary page D1 to D3)."""

from datetime import date

from django.test import SimpleTestCase, TestCase

from apps.referentiels.models import TypeContrat

from .durees import Anciennete, age_au, ajoute_mois, anciennete_au, duree
from .models import Agent, Contrat


class AjouteMoisTests(SimpleTestCase):
    def test_plain_and_across_years(self):
        self.assertEqual(ajoute_mois(date(2020, 3, 14), 1), date(2020, 4, 14))
        self.assertEqual(ajoute_mois(date(2020, 11, 30), 3), date(2021, 3, 1))
        self.assertEqual(ajoute_mois(date(2020, 12, 5), 12), date(2021, 12, 5))

    def test_missing_day_rolls_to_the_first_of_next_month(self):
        self.assertEqual(ajoute_mois(date(2021, 1, 31), 1), date(2021, 3, 1))
        self.assertEqual(ajoute_mois(date(2021, 3, 31), 1), date(2021, 5, 1))
        self.assertEqual(ajoute_mois(date(2020, 2, 29), 12), date(2021, 3, 1))
        self.assertEqual(ajoute_mois(date(2020, 2, 29), 48), date(2024, 2, 29))


class AgeTests(SimpleTestCase):
    def test_completed_years_around_the_birthday(self):
        naissance = date(1985, 3, 14)
        self.assertEqual(age_au(naissance, date(2025, 3, 13)), 39)
        self.assertEqual(age_au(naissance, date(2025, 3, 14)), 40)
        self.assertEqual(age_au(naissance, date(2025, 3, 15)), 40)

    def test_born_on_29_february(self):
        naissance = date(2000, 2, 29)
        self.assertEqual(age_au(naissance, date(2025, 2, 28)), 24)
        self.assertEqual(age_au(naissance, date(2025, 3, 1)), 25)
        self.assertEqual(age_au(naissance, date(2024, 2, 28)), 23)
        self.assertEqual(age_au(naissance, date(2024, 2, 29)), 24)

    def test_on_the_birth_day(self):
        self.assertEqual(age_au(date(2000, 1, 1), date(2000, 1, 1)), 0)


class DureeTests(SimpleTestCase):
    def test_same_day(self):
        self.assertEqual(duree(date(2020, 3, 1), date(2020, 3, 1)), Anciennete(0, 0, 0))

    def test_years_months_days(self):
        self.assertEqual(duree(date(2010, 6, 15), date(2022, 9, 20)), Anciennete(12, 3, 5))
        self.assertEqual(duree(date(2010, 6, 15), date(2022, 9, 14)), Anciennete(12, 2, 30))

    def test_across_month_ends_and_leap_days(self):
        self.assertEqual(duree(date(2021, 1, 31), date(2021, 2, 28)), Anciennete(0, 0, 28))
        self.assertEqual(duree(date(2021, 1, 31), date(2021, 3, 1)), Anciennete(0, 1, 0))
        self.assertEqual(duree(date(2020, 2, 29), date(2021, 2, 28)), Anciennete(0, 11, 30))
        self.assertEqual(duree(date(2020, 2, 29), date(2021, 3, 1)), Anciennete(1, 0, 0))
        self.assertEqual(duree(date(2024, 2, 1), date(2024, 3, 1)), Anciennete(0, 1, 0))


class AncienneteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cdd = TypeContrat.objects.create(
            code="CDD", nom="Contrat à durée déterminée", duree_determinee=True,
            periode_essai=True, date_ouverture=date(2000, 1, 1),
        )  # fmt: skip
        cls.cdi = TypeContrat.objects.create(
            code="CDI", nom="Contrat à durée indéterminée", duree_determinee=False,
            periode_essai=True, date_ouverture=date(2000, 1, 1),
        )  # fmt: skip

    def agent(self, *contrats):
        agent = Agent.objects.create(
            matricule=f"T/{Agent.objects.count() + 1}", nom="Mbuyi", sexe="M",
            date_naissance=date(1980, 1, 1), lieu_naissance="Kinshasa",
        )  # fmt: skip
        for debut, fin in contrats:
            Contrat.objects.create(
                agent=agent, type_contrat=self.cdd if fin else self.cdi,
                date_debut=debut, date_fin=fin,
            )  # fmt: skip
        return agent

    def test_without_contract(self):
        self.assertIsNone(anciennete_au(self.agent(), date(2025, 1, 1)))

    def test_from_the_hiring_day(self):
        agent = self.agent((date(2020, 3, 1), None))
        self.assertIsNone(anciennete_au(agent, date(2020, 2, 29)))
        self.assertEqual(anciennete_au(agent, date(2020, 3, 1)), Anciennete(0, 0, 0))
        self.assertEqual(anciennete_au(agent, date(2025, 6, 10)), Anciennete(5, 3, 9))

    def test_future_first_contract(self):
        agent = self.agent((date(2030, 1, 1), None))
        self.assertIsNone(anciennete_au(agent, date(2025, 1, 1)))

    def test_gap_between_contracts_counts(self):
        agent = self.agent((date(2018, 1, 1), date(2018, 12, 31)), (date(2020, 1, 1), None))
        # In the gap, a later contract is signed: seniority runs on.
        self.assertEqual(anciennete_au(agent, date(2019, 7, 1)), Anciennete(1, 6, 0))
        self.assertEqual(anciennete_au(agent, date(2021, 1, 1)), Anciennete(3, 0, 0))

    def test_stops_after_the_last_contract(self):
        agent = self.agent((date(2018, 1, 1), date(2018, 12, 31)),
                           (date(2019, 1, 1), date(2022, 12, 31)))  # fmt: skip
        self.assertEqual(anciennete_au(agent, date(2022, 12, 31)), Anciennete(4, 11, 30))
        self.assertEqual(anciennete_au(agent, date(2023, 1, 1)), Anciennete(5, 0, 0))
        self.assertEqual(anciennete_au(agent, date(2030, 6, 1)), Anciennete(5, 0, 0))
