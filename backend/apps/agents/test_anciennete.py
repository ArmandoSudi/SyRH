"""Seniority net of the suspensions that do not count. See specs/2026-12-02-seniority (D2 to D8)."""

from datetime import date

from apps.referentiels.models import TypeContrat
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from .durees import anciennete_au, carriere_au
from .models import Agent, Contrat
from .test_suspensions import Base

JOUR = date(2025, 1, 1)


class Base2(Base):
    def anciennete(self, agent, jour=JOUR):
        return anciennete_au(Agent.objects.get(pk=agent.pk), jour)


class WithoutSuspensionTests(Base2):
    def test_unchanged_with_its_next_annuite(self):
        a = self.anciennete(self.attache.agent)
        self.assertEqual(a[:3], (10, 0, 0))
        self.assertEqual((a.jours_non_comptes, a.date_reference, a.prochaine_annuite, a.suspendue),
                         (0, D2015, date(2026, 1, 1), False))  # fmt: skip


class DisponibiliteTests(Base2):
    def test_ended_by_a_reprise(self):
        agent = self.attache.agent
        row = self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        self.reprendre(row, date(2022, 1, 1))
        a = self.anciennete(agent)
        self.assertEqual(a.jours_non_comptes, 731)
        self.assertEqual(a.date_reference, date(2017, 1, 1))
        self.assertEqual(a[:3], (8, 0, 0))
        self.assertEqual((a.prochaine_annuite, a.suspendue), (date(2026, 1, 1), False))

    def test_past_its_end_without_reprise(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        a = self.anciennete(agent)
        # 1827 days taken out, two leap days among them: the reference date moves by days.
        self.assertEqual((a.jours_non_comptes, a.date_reference), (1827, date(2020, 1, 2)))
        self.assertEqual(a[:3], (4, 11, 30))
        self.assertEqual((a.prochaine_annuite, a.suspendue), (None, True))

    def test_a_renewal_then_an_early_reprise(self):
        agent = self.attache.agent
        first = self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        renewal = self.suspension(date(2022, 1, 1), date(2022, 12, 31), agent=agent,
                                  renouvelle=first)  # fmt: skip
        renewal.save()
        renewal = self.attacher(renewal, "disponibilite", S.VALIDEE)
        self.reprendre(renewal, date(2022, 7, 1))
        self.assertEqual(self.anciennete(agent).jours_non_comptes, 731 + 181)

    def test_the_day_before_and_the_first_day(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        self.assertFalse(self.anciennete(agent, date(2019, 12, 31)).suspendue)
        first = self.anciennete(agent, date(2020, 1, 1))
        self.assertEqual((first.jours_non_comptes, first.suspendue), (0, True))
        self.assertEqual(self.anciennete(agent, date(2020, 1, 2)).jours_non_comptes, 1)


class OtherCasesTests(Base2):
    def test_a_detachement_counts(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent, type_suspension=self.deta)
        a = self.anciennete(agent)
        self.assertEqual((a[:3], a.jours_non_comptes, a.suspendue), ((10, 0, 0), 0, False))

    def test_pending_or_rejected_change_nothing(self):
        for user, statut in ((self.attache, S.BROUILLON), (self.juriste, S.SOUMISE),
                             (self.attache_baut, S.REJETEE)):  # fmt: skip
            with self.subTest(statut):
                self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=user.agent, statut=statut)
                self.assertEqual(self.anciennete(user.agent).jours_non_comptes, 0)

    def test_a_pending_reprise_does_not_end_it(self):
        agent = self.attache.agent
        row = self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        self.reprendre(row, date(2022, 1, 1), statut=S.SOUMISE)
        self.assertEqual(self.anciennete(agent).jours_non_comptes, 1827)

    def test_not_counted_twice_after_the_last_contract(self):
        cdd = TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=D2015,
                               date_fin=date(2023, 12, 31))  # fmt: skip
        self.saisir(date(2023, 6, 1), date(2023, 12, 31), agent=agent)
        a = self.anciennete(agent)
        self.assertEqual(
            (a.jours_non_comptes, a.prochaine_annuite, a.suspendue), (214, None, False)
        )

    def test_a_flag_corrected_in_place_applies_to_past_suspensions(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent, type_suspension=self.deta)
        self.deta.compte_anciennete = False
        self.deta.save()
        self.assertEqual(self.anciennete(agent).jours_non_comptes, 1827)

    def test_the_career_is_the_same_measure(self):
        agent = Agent.objects.get(pk=self.attache.agent.pk)
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        self.assertEqual(carriere_au(agent, JOUR), anciennete_au(agent, JOUR))
