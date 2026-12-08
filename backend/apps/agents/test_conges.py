"""Annual leave: days earned, taken, carried over and the balance. See
specs/2026-12-07-annual-leave (D3 to D10; validation A1 to A3)."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError

from apps.referentiels.models import Cle, JourFerie, Parametre
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation

from . import conges
from .models import (
    SOLDE_JOURS_HORS,
    SOLDE_MOTIF_REQUIS,
    SOLDE_NEVER_DELETED,
    SOLDE_VALIDE,
    Agent,
    Contrat,
    SoldeConge,
)
from .test_absences import Base

C = conges


def lundi(annee, mois, jour):
    return date(annee, mois, jour)


class JoursOuvresTests(Base):
    """A2: working days, Monday to Friday, without holidays; split by year."""

    def test_two_weeks_count_ten_days(self):
        self.assertEqual(C.jours_ouvres(date(2025, 3, 3), date(2025, 3, 16)), 10)

    def test_a_holiday_on_a_weekday_does_not_count(self):
        # 30 June 2025, Indépendance, is a Monday.
        self.assertEqual(C.jours_ouvres(date(2025, 6, 30), date(2025, 7, 4)), 4)

    def test_a_one_off_holiday_counts_its_year_only_and_a_closed_one_no_longer(self):
        JourFerie.objects.create(
            nom="Deuil", jour=12, mois=3, annee=2025, date_ouverture=date(2025, 1, 1)
        )
        JourFerie.objects.create(nom="Ancien", jour=13, mois=3, date_ouverture=date(2015, 1, 1),
                                 date_fermeture=date(2025, 1, 1))  # fmt: skip
        self.assertEqual(C.jours_ouvres(date(2025, 3, 10), date(2025, 3, 14)), 4)
        self.assertEqual(C.jours_ouvres(date(2026, 3, 9), date(2026, 3, 13)), 5)
        self.assertEqual(C.jours_ouvres(date(2024, 3, 11), date(2024, 3, 15)), 4)

    def test_a_leave_across_new_year_splits_between_the_years(self):
        feries = JourFerie.objects.dates(date(2025, 12, 1), date(2026, 1, 31))
        # 25 December and 1 January are holidays.
        self.assertEqual(C.par_annee(date(2025, 12, 22), date(2026, 1, 2), feries),
                         {2025: 7, 2026: 1})  # fmt: skip


class DroitTests(Base):
    """A1: the days a year earns. The attaché's CDI runs from 01/01/2015."""

    @property
    def lui(self) -> Agent:
        return C.agent_pour_conges(self.attache.agent.pk)

    def test_a_full_year_earns_twelve_days_and_the_seniority_bonus(self):
        self.assertEqual(C.droit(self.lui, 2016).droit, 12)  # 2 years on 31/12
        self.assertEqual(C.droit(self.lui, 2020).droit, 13)  # 6 years: 1 day more
        d = C.droit(self.lui, 2025)  # 11 years: 2 days more
        self.assertEqual((d.mois_annee, d.bonus, d.droit), (12, 2, 14))

    def test_earned_to_date_differs_from_the_whole_year(self):
        d = C.droit(self.lui, 2025, date(2025, 3, 31))
        self.assertEqual((d.mois, d.acquis, d.droit), (3, 3, 14))
        d = C.droit(self.lui, 2025, date(2025, 6, 30))
        self.assertEqual((d.mois, d.acquis), (6, 7))  # 6 days and half the bonus

    def test_a_contract_starting_in_the_year_earns_its_whole_months(self):
        agent = Agent.objects.create(matricule="ARPTC/0099/2025", nom="Neuf", prenom="Agent",
                                     sexe="M", date_naissance=date(1995, 1, 1))  # fmt: skip
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2025, 3, 15))
        d = C.droit(C.agent_pour_conges(agent.pk), 2025)
        self.assertEqual((d.mois_annee, d.droit), (9, 9))

    def test_an_exit_stops_the_months(self):
        self.sortir(date(2025, 6, 30))
        d = C.droit(self.lui, 2025)
        self.assertEqual((d.mois_annee, d.droit), (6, 7))

    def test_a_suspension_that_does_not_count_earns_nothing(self):
        self.saisir(date(2024, 1, 1), date(2025, 12, 31))  # mise en disponibilité
        self.assertEqual(C.droit(self.lui, 2024).droit, 0)
        self.assertEqual(C.droit(self.lui, 2023).droit, 13)

    def test_a_changed_parameter_applies_from_its_opening(self):
        row = Parametre.objects.get(cle=Cle.JOURS_CONGE_MOIS)
        row.date_fermeture = date(2024, 1, 1)
        row.save()
        Parametre.objects.create(
            cle=Cle.JOURS_CONGE_MOIS, valeur=2, date_ouverture=date(2024, 1, 1)
        )
        self.assertEqual(C.droit(self.lui, 2023).droit, 13)
        self.assertEqual(C.droit(self.lui, 2024).droit, 26)


class HistoriqueTests(Base):
    """A2, A3: days taken, carry-over, expiry, opening balance."""

    @property
    def lui(self) -> Agent:
        return C.agent_pour_conges(self.attache.agent.pk)

    def annee(self, annee, jour=None):
        return C.annee_conge(self.lui, annee, jour or date(2025, 12, 31))

    def test_without_leave_each_year_carries_its_days_and_loses_the_previous_carry(self):
        a = self.annee(2025)
        self.assertEqual((a.report, a.droit, a.acquis), (14, 14, 14))  # 2024 carried
        self.assertEqual(self.annee(2024).perdus, 13)  # 2023's days, not taken in 2024
        self.assertEqual(a.solde, 28)

    def test_carried_days_are_taken_first_and_the_rest_lost(self):
        self.absenter(debut=date(2025, 3, 10), fin=date(2025, 3, 14))  # 5 days
        a = self.annee(2025)
        self.assertEqual((a.pris, a.perdus, a.solde), (5, 9, 23))
        self.assertEqual(self.annee(2026, date(2026, 1, 15)).report, 14)  # 2025's days, whole

    def test_status_counts_validated_and_pending_not_drafts_rejected_or_cancelled(self):
        self.absenter(debut=date(2025, 3, 10), fin=date(2025, 3, 14))
        self.absenter(debut=date(2025, 4, 7), fin=date(2025, 4, 8), statut=S.SOUMISE)
        self.absenter(debut=date(2025, 5, 5), fin=date(2025, 5, 6), statut=S.BROUILLON)
        self.absenter(debut=date(2025, 6, 2), fin=date(2025, 6, 3), statut=S.REJETEE)
        annulee = self.absenter(debut=date(2025, 7, 7), fin=date(2025, 7, 8))
        from .absences import annuler

        annuler(annulee, "Erreur", self.attache)
        a = self.annee(2025)
        self.assertEqual((a.pris, a.en_attente), (5, 2))
        self.assertEqual([c["jours"] for c in a.conges], [5, 2])

    def test_a_shortened_leave_counts_to_its_actual_end(self):
        row = self.absenter(debut=date(2025, 3, 10), fin=date(2025, 3, 14))
        from .absences import raccourcir

        raccourcir(row, date(2025, 3, 11), self.attache)
        self.assertEqual(self.annee(2025).pris, 2)

    def test_other_absence_types_do_not_count(self):
        self.absenter(self.circ, debut=date(2025, 3, 10), fin=date(2025, 3, 12))
        self.assertEqual(self.annee(2025).pris, 0)

    def test_a_negative_balance_carries_as_negative(self):
        SoldeConge.objects.create(agent=self.attache.agent, annee=2024, jours=Decimal("-2"),
                                  motif="Registre")  # fmt: skip
        self.assertEqual(self.annee(2024).solde, 12)
        self.assertEqual(self.annee(2025).report, 12)  # 14 earned, 2 owed

    def test_the_opening_balance_replaces_the_carry_and_starts_the_history(self):
        SoldeConge.objects.create(agent=self.attache.agent, annee=2025, jours=Decimal("4.5"),
                                  motif="Registre")  # fmt: skip
        a = self.annee(2025)
        self.assertEqual(
            (a.report, a.report_initial, a.solde), (Decimal("4.5"), True, Decimal("18.5"))
        )
        self.assertIsNone(self.annee(2024))

    def test_an_opening_balance_not_validated_is_ignored(self):
        row = SoldeConge.objects.create(agent=self.attache.agent, annee=2025, jours=10,
                                        motif="Registre")  # fmt: skip
        self.attacher(row, TypeOperation.SOLDE_CONGE, S.SOUMISE)
        self.assertEqual(self.annee(2025).report, 14)

    def test_the_balance_on_a_day_counts_the_days_earned_so_far(self):
        self.absenter(debut=date(2025, 3, 10), fin=date(2025, 3, 14))
        self.assertEqual(C.solde(self.lui, date(2025, 3, 31)), 14 + 3 - 5)

    def test_no_history_without_contract(self):
        agent = Agent.objects.create(matricule="ARPTC/0098/2025", nom="Sans", prenom="Contrat",
                                     sexe="F", date_naissance=date(1990, 1, 1))  # fmt: skip
        self.assertIsNone(C.solde(C.agent_pour_conges(agent.pk), date(2025, 6, 1)))


class SoldeCongeTests(Base):
    """A5: the opening balance record."""

    def test_rules_on_their_fields(self):
        row = SoldeConge(agent=self.attache.agent, annee=2025, jours=Decimal("1.3"), motif=" ")
        with self.assertRaises(ValidationError) as ctx:
            row.full_clean()
        self.assertEqual(ctx.exception.message_dict["jours"], [SOLDE_JOURS_HORS])
        self.assertEqual(ctx.exception.message_dict["motif"], [SOLDE_MOTIF_REQUIS])

    def test_one_per_agent_frozen_once_validated_never_deleted(self):
        row = SoldeConge.objects.create(agent=self.attache.agent, annee=2025, jours=3, motif="R")
        row = self.attacher(row, TypeOperation.SOLDE_CONGE, S.VALIDEE)
        row.jours = 4
        with self.assertRaises(ValidationError) as ctx:
            row.save()
        self.assertEqual(ctx.exception.message_dict["__all__"], [SOLDE_VALIDE])
        with self.assertRaisesMessage(PermissionError, SOLDE_NEVER_DELETED):
            row.delete()
        autre = SoldeConge(agent=self.attache.agent, annee=2024, jours=1, motif="R")
        with self.assertRaises(ValidationError) as ctx:
            autre.full_clean()
        self.assertIn("agent", ctx.exception.message_dict)
