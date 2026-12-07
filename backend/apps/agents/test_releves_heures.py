"""Overtime in the monthly statement. See specs/2026-12-07-overtime (validation A3, A4)."""

from datetime import date

from apps.referentiels.models import JourFerie
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import heures_sup, releves
from .models import RELEVE_FIGE, LigneHeures
from .test_access import member
from .test_heures_sup import Base as HeuresBase
from .test_releves import AVRIL, MAI, MARS
from .test_releves import Base as RelevesBase


class RelevesHeuresTests(HeuresBase, RelevesBase):
    def minutes(self, releve) -> list[tuple]:
        return list(releve.heures.values_list("agent_id", "mois", "tranche", "minutes"))

    def test_frozen_per_band_with_the_absences_unchanged(self):
        self.injustifier(date(2025, 3, 10))
        row = self.heures()  # 17:00 to 20:00
        self.heures(date(2025, 3, 13), statut=S.SOUMISE)
        releve = releves.soumettre(MARS, self.personnel)
        heures_sup.annuler(row, "Non fait", self.personnel)
        page = self.page(MARS)
        (ligne,) = page["heures"]
        self.assertEqual((ligne["agent"], ligne["minutes"], ligne["unite_nom"]),
                         (self.lui.pk, 180, "Unité BCAR"))  # fmt: skip
        self.assertEqual(ligne["tranches"], {"jour": 120, "nuit": 60, "repos": 0, "ferie": 0})
        self.assertEqual([(a["date"], a["minutes"]) for a in page["heures_en_attente"]],
                         [("2025-03-13", 180)])  # fmt: skip
        self.assertEqual(self.lignes(releve), [(self.lui.pk, MARS, "non_remuneree", 1)])
        ligne = LigneHeures.objects.first()
        for action in (ligne.save, ligne.delete):
            with self.assertRaisesMessage(PermissionError, RELEVE_FIGE):
                action()

    def test_the_last_night_is_split_between_two_months(self):
        self.heures(date(2025, 3, 31), "22:00", "02:00")
        self.assertEqual(self.minutes(self.transmettre(MARS)), [(self.lui.pk, MARS, "nuit", 120)])
        self.assertEqual(self.minutes(self.transmettre(AVRIL)), [(self.lui.pk, AVRIL, "nuit", 120)])

    def test_late_and_cancelled_entries_corrected_once(self):
        row = self.heures(fin="19:00")
        self.transmettre(MARS)
        heures_sup.annuler(row, "Non fait", self.personnel)
        self.heures(date(2025, 3, 16), "09:00", "10:00", agent=self.elle)
        self.assertEqual(
            {(li["agent"], li["mois"], li["minutes"])
             for li in self.page(AVRIL)["corrections_heures"]},
            {(self.lui.pk, "2025-03", -120), (self.elle.pk, "2025-03", 60)},
        )  # fmt: skip
        self.assertCountEqual(self.minutes(self.transmettre(AVRIL)), [
            (self.lui.pk, MARS, "jour", -120), (self.elle.pk, MARS, "repos", 60),
        ])  # fmt: skip
        self.assertEqual(self.minutes(self.transmettre(MAI)), [])

    def test_a_holiday_added_late_moves_the_minutes(self):
        self.heures()
        self.transmettre(MARS)
        JourFerie.objects.create(nom="Deuil", jour=11, mois=3, annee=2025, date_ouverture=D2015)
        self.assertCountEqual(self.minutes(self.transmettre(AVRIL)), [
            (self.lui.pk, MARS, "ferie", 180), (self.lui.pk, MARS, "jour", -120),
            (self.lui.pk, MARS, "nuit", -60),
        ])  # fmt: skip

    def test_a_month_validated_without_overtime_comes_in_full(self):
        self.transmettre(MARS)  # as before phase 5.6: no LigneHeures
        self.heures(fin="18:00")
        self.assertEqual(self.minutes(self.transmettre(AVRIL)), [(self.lui.pk, MARS, "jour", 60)])

    def test_by_service_and_without_the_work_or_its_document(self):
        self.heures()
        self.heures(date(2025, 3, 13), statut=S.SOUMISE)
        page = self.page(MARS, member("paie", "Rémunération"), unite=self.scar.pk)
        self.assertEqual((len(page["heures"]), len(page["heures_en_attente"])), (1, 1))
        self.assertNotIn("Inventaire", str(page))
        self.assertNotIn("autoris", str(page))
        vide = self.page(MARS, unite=self.baut.pk)
        self.assertEqual((vide["heures"], vide["heures_en_attente"]), ([], []))
