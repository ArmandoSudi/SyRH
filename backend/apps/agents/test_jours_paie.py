"""Days of absence for pay: the count. See specs/2026-12-07-absence-days-pay (validation A1)."""

from datetime import date

from apps.referentiels.models import Cle, JourFerie, Parametre, TypeAbsence
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import absences
from .jours_paie import decompte
from .test_maladies import Base as MaladieBase

FEVRIER, MARS, JUILLET = date(2025, 2, 1), date(2025, 3, 1), date(2025, 7, 1)  # 24, 26, 27 days


class Base(MaladieBase):
    """« Absence injustifiée » is unpaid, with validation and no piece."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.injustifiee = TypeAbsence.objects.create(
            code="TINJ", nom="Absence injustifiée", effet_paie="non_remuneree",
            date_ouverture=D2015,
        )  # fmt: skip

    def injustifier(self, debut, fin=None, **extra):
        return self.absenter(self.injustifiee, debut, fin or debut, agent=self.lui, **extra)

    def jours(self, mois, agent=None) -> dict:
        comptes = decompte(mois, mois)[mois].get((agent or self.lui).pk, {})
        return {effet: (c.jours, c.calendaires) for effet, c in comptes.items()}


class DecompteTests(Base):
    def test_saturdays_count_sundays_and_holidays_do_not(self):
        self.injustifier(date(2025, 3, 6), date(2025, 3, 11))  # Thursday to Tuesday
        self.assertEqual(self.jours(MARS), {"non_remuneree": (5, 6)})
        JourFerie.objects.create(nom="Deuil", jour=10, mois=3, annee=2025, date_ouverture=D2015)
        self.assertEqual(self.jours(MARS), {"non_remuneree": (4, 6)})

    def test_split_over_the_months_to_the_actual_end(self):
        row = self.injustifier(date(2025, 2, 27), date(2025, 4, 4))
        mois = decompte(FEVRIER, date(2025, 4, 1))
        totaux = [m[self.lui.pk]["non_remuneree"] for m in mois.values()]
        self.assertEqual([c.jours for c in totaux][:2], [2, 26])
        self.assertEqual([c.calendaires for c in totaux], [2, 31, 4])
        self.assertEqual(totaux[0].absences, [
            {"type_nom": "Absence injustifiée", "du": "2025-02-27", "au": "2025-02-28"}
        ])  # fmt: skip
        absences.raccourcir(row, date(2025, 3, 4), self.personnel)
        self.assertEqual(self.jours(MARS), {"non_remuneree": (3, 4)})
        self.assertEqual(self.jours(date(2025, 4, 1)), {})
        absences.annuler(row, "Erreur de saisie", self.personnel)
        self.assertEqual(self.jours(MARS), {})

    def test_only_validated_absences_that_change_pay(self):
        for jour, statut in ((3, S.BROUILLON), (4, S.SOUMISE), (5, S.A_APPROUVER), (6, S.REJETEE)):
            self.injustifier(date(2025, 3, jour), statut=statut)
        self.absenter(self.conge, date(2025, 3, 10), date(2025, 3, 14), agent=self.lui)
        self.absenter(self.libre, date(2025, 3, 17), date(2025, 3, 17), agent=self.lui, statut=None)
        self.assertEqual(self.jours(MARS), {})

    def test_a_full_month_is_the_base_whatever_its_length(self):
        self.injustifier(FEVRIER, date(2025, 3, 31))
        self.injustifier(JUILLET, date(2025, 7, 31))
        for mois, calendaires in ((FEVRIER, 28), (MARS, 31), (JUILLET, 31)):
            with self.subTest(mois=mois):
                self.assertEqual(self.jours(mois), {"non_remuneree": (26, calendaires)})

    def test_a_day_worked_is_a_day_paid(self):
        self.injustifier(JUILLET, date(2025, 7, 30))  # 26 of 27
        self.assertEqual(self.jours(JUILLET), {"non_remuneree": (25, 30)})
        self.injustifier(FEVRIER, date(2025, 2, 27))  # 23 of 24
        self.assertEqual(self.jours(FEVRIER), {"non_remuneree": (23, 27)})

    def test_two_effects_over_a_full_month_add_up_to_the_base(self):
        self.absenter(self.maladie, FEVRIER, date(2025, 2, 10), agent=self.lui)  # 8 days
        self.injustifier(date(2025, 2, 11), date(2025, 2, 28))  # 16 days
        self.assertEqual(self.jours(FEVRIER),
                         {"retenue_salaire": (8, 10), "non_remuneree": (18, 18)})  # fmt: skip

    def test_on_a_tie_the_heaviest_effect_takes_the_difference(self):
        self.absenter(self.maladie, FEVRIER, date(2025, 2, 14), agent=self.lui)  # 12 days
        self.injustifier(date(2025, 2, 15), date(2025, 2, 28))  # 12 days
        self.assertEqual(self.jours(FEVRIER),
                         {"retenue_salaire": (12, 14), "non_remuneree": (14, 14)})  # fmt: skip

    def test_the_parameter_applies_from_its_opening(self):
        self.injustifier(FEVRIER, date(2025, 3, 31))
        row = Parametre.objects.get(cle=Cle.JOURS_BASE_PAIE)
        self.assertEqual(row.valeur, 26)
        row.date_fermeture = MARS
        row.save()
        Parametre.objects.create(cle=Cle.JOURS_BASE_PAIE, valeur=30, date_ouverture=MARS)
        self.assertEqual(self.jours(FEVRIER)["non_remuneree"][0], 26)
        self.assertEqual(self.jours(MARS)["non_remuneree"][0], 30)
