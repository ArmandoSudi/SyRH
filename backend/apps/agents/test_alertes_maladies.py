"""The sick and maternity leave alerts. See specs/2026-12-07-maternity-sickness (A5)."""

from datetime import date, timedelta

from apps.alertes import moteur
from apps.alertes.models import Alerte
from apps.referentiels.models import Cle, Parametre, TypeAlerte
from apps.validations.models import StatutOperation as S

from . import absences
from .alertes import LIMITE_MALADIE, MALADIES_REPETEES, PERSONNEL, RETOUR_MATERNITE
from .test_maladies import Base as MaladieBase

J = date(2025, 6, 16)  # a Monday


def jours(n: int) -> date:
    return J + timedelta(days=n)


class Base(MaladieBase):
    def alertes(self, code, jour=J, etat="ouverte"):
        moteur.calculer(jour)
        return list(Alerte.objects.filter(type__code=code, etat=etat)
                    .values_list("agent", "objet_id", "echeance"))  # fmt: skip

    def malade(self, debut, fin, statut=S.VALIDEE):
        return self.absenter(self.maladie, debut, fin, agent=self.lui, statut=statut)


class TypeTests(Base):
    def test_types_with_lead_times_and_default_recipients(self):
        for code, delais, groupes in (
            (LIMITE_MALADIE, [30], {*PERSONNEL, "Direction RH"}),
            (RETOUR_MATERNITE, [15], set(PERSONNEL)),
            (MALADIES_REPETEES, [366], {"Direction RH"}),
        ):
            row = TypeAlerte.objects.get(code=code)
            self.assertEqual(row.delais_jours, delais)
            self.assertEqual(set(row.groupes.values_list("name", flat=True)), groupes)


class LimiteTests(Base):
    """D14. Six months from 2 June 2025 are 183 days."""

    def test_the_due_date_follows_earlier_certificates(self):
        self.malade(date(2025, 1, 1), date(2025, 5, 10))  # 130 days: 53 left from 2 June
        row = self.malade(date(2025, 6, 2), date(2025, 6, 20))
        limite = date(2025, 6, 2) + timedelta(days=53)  # the 54th day
        self.assertEqual(self.alertes(LIMITE_MALADIE, limite - timedelta(days=39)), [])
        # Opened 30 days ahead, while the planned leave still runs.
        absences.annuler(row, "Nouveau certificat", self.personnel)
        row = self.malade(date(2025, 6, 2), date(2025, 7, 20))
        self.assertEqual(self.alertes(LIMITE_MALADIE, limite - timedelta(days=31)), [])
        attendu = [(self.lui.pk, row.pk, limite)]
        self.assertEqual(self.alertes(LIMITE_MALADIE, limite - timedelta(days=30)), attendu)
        self.assertEqual(self.alertes(LIMITE_MALADIE, limite - timedelta(days=20)), attendu)
        absences.raccourcir(row, date(2025, 7, 1), self.personnel)
        self.assertEqual(self.alertes(LIMITE_MALADIE, limite - timedelta(days=19)), [])

    def test_none_once_passed_nor_when_only_pending(self):
        self.malade(date(2025, 1, 1), date(2025, 6, 10))
        self.malade(date(2025, 6, 11), date(2025, 6, 30), S.SOUMISE)
        self.assertEqual(self.alertes(LIMITE_MALADIE), [])
        self.malade(date(2025, 7, 1), date(2025, 8, 31))
        self.assertEqual(self.alertes(LIMITE_MALADIE, date(2025, 8, 1)), [])


class RetourTests(Base):
    def test_opens_fifteen_days_ahead_and_follows_an_early_return(self):
        row = self.absenter(self.maternite, date(2025, 4, 1), None, agent=self.elle)  # to 30/06
        self.assertEqual(self.alertes(RETOUR_MATERNITE, date(2025, 6, 15)), [])
        self.assertEqual(self.alertes(RETOUR_MATERNITE, date(2025, 6, 16)),
                         [(self.elle.pk, row.pk, date(2025, 7, 1))])  # fmt: skip
        absences.raccourcir(row, date(2025, 6, 22), self.personnel)
        self.assertEqual(self.alertes(RETOUR_MATERNITE, date(2025, 6, 17)),
                         [(self.elle.pk, row.pk, date(2025, 6, 23))])  # fmt: skip
        absences.annuler(row, "Erreur de saisie", self.personnel)
        self.assertEqual(self.alertes(RETOUR_MATERNITE, date(2025, 6, 18)), [])


class RepeteesTests(Base):
    def test_three_separate_leaves_until_the_first_is_a_year_old(self):
        self.malade(date(2025, 2, 3), date(2025, 2, 4))
        self.malade(date(2025, 3, 3), date(2025, 3, 7))  # Friday
        self.malade(date(2025, 3, 10), date(2025, 3, 11))  # Monday: the same leave
        self.assertEqual(self.alertes(MALADIES_REPETEES), [])
        troisieme = self.malade(date(2025, 6, 2), date(2025, 6, 3))
        attendu = [(self.lui.pk, troisieme.pk, date(2026, 2, 3))]
        self.assertEqual(self.alertes(MALADIES_REPETEES), attendu)
        self.assertEqual(self.alertes(MALADIES_REPETEES, jours(1)), attendu)
        absences.annuler(troisieme, "Erreur de saisie", self.personnel)
        self.assertEqual(self.alertes(MALADIES_REPETEES, jours(2)), [])

    def test_a_fourth_leave_opens_a_new_alert_and_the_count_falls_by_itself(self):
        for mois in (2, 3, 4):
            self.malade(date(2025, mois, 3), date(2025, mois, 3))
        self.alertes(MALADIES_REPETEES, date(2025, 4, 14))
        quatrieme = self.malade(date(2025, 6, 2), date(2025, 6, 3))
        self.assertEqual(self.alertes(MALADIES_REPETEES),
                         [(self.lui.pk, quatrieme.pk, date(2026, 3, 3))])  # fmt: skip
        self.assertEqual(self.alertes(MALADIES_REPETEES, date(2026, 3, 3)), [])

    def test_the_parameter_sets_the_number_and_pending_leave_does_not_count(self):
        self.malade(date(2025, 2, 3), date(2025, 2, 4))
        self.malade(date(2025, 3, 3), date(2025, 3, 4))
        self.malade(date(2025, 4, 3), date(2025, 4, 4), S.SOUMISE)
        self.assertEqual(self.alertes(MALADIES_REPETEES), [])
        Parametre.objects.filter(cle=Cle.MALADIES_REPETEES).update_audited(None, valeur=2)
        self.assertEqual(len(self.alertes(MALADIES_REPETEES, jours(1))), 1)

    def test_none_after_an_exit(self):
        for mois in (2, 3, 4):
            self.malade(date(2025, mois, 3), date(2025, mois, 3))
        self.sortir(date(2025, 5, 2), agent=self.lui)
        self.assertEqual(self.alertes(MALADIES_REPETEES), [])
