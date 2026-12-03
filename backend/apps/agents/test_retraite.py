"""The forecast retirement of an agent. See specs/2026-12-03-retirement-forecast (D1 to D9)."""

from datetime import date

from apps.referentiels.models import Cle, Parametre, ParametreManquant, TypeContrat
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from .durees import EN_RETARD, Motif, Seuils, marque, retraite_prevue
from .models import Agent, Contrat
from .test_sortie_agent import Base as SortieBase

JOUR = date(2025, 1, 1)
SEUILS = Seuils(65, 30)


class Base(SortieBase):
    def prevue(self, agent, jour=JOUR, seuils=SEUILS):
        return retraite_prevue(Agent.objects.get(pk=agent.pk), jour, seuils)

    def ne_le(self, agent, naissance):
        agent = Agent.objects.get(pk=agent.pk)
        agent.date_naissance = naissance
        agent.save()

    def cdd(self):
        return TypeContrat.objects.create(code="CDD", nom="CDD", duree_determinee=True,
                                          periode_essai=False, date_ouverture=D2015)  # fmt: skip


class EarliestTests(Base):
    def test_the_career_first(self):
        # Born 1985, hired 2015: 30 years of career before 65 years of age.
        r = self.prevue(self.attache.agent)
        self.assertEqual((r.date, r.motif), (date(2044, 12, 31), Motif.CARRIERE))
        self.assertEqual((r.date_age, r.date_carriere), (date(2049, 12, 31), date(2044, 12, 31)))
        self.assertEqual((r.marque, r.carriere_suspendue, r.donnees_incompletes, r.date_sortie),
                         (None, False, False, None))  # fmt: skip

    def test_the_age_first(self):
        self.ne_le(self.attache.agent, date(1960, 6, 15))
        r = self.prevue(self.attache.agent)
        self.assertEqual((r.date, r.motif), (date(2025, 6, 14), Motif.AGE))
        self.assertEqual(r.marque, "6")

    def test_a_tie_goes_to_the_age(self):
        r = self.prevue(self.attache.agent, seuils=Seuils(60, 30))
        self.assertEqual(r.date_age, r.date_carriere)
        self.assertEqual(r.motif, Motif.AGE)
        self.assertEqual(r.as_dict()["motif_nom"], "Limite d'âge")


class LeapDayTests(Base):
    def test_born_on_29_february(self):
        # 65 is reached on 1 March 2029, a common year: the last day is 28 February.
        self.ne_le(self.attache.agent, date(1964, 2, 29))
        r = self.prevue(self.attache.agent)
        self.assertEqual((r.date, r.motif), (date(2029, 2, 28), Motif.AGE))
        self.assertEqual(self.prevue(self.attache.agent, seuils=Seuils(64, 30)).date,
                         date(2028, 2, 28))  # fmt: skip

    def test_hired_on_29_february(self):
        agent = self.agent("Bissextile")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2016, 2, 29))
        r = self.prevue(agent)
        # 30 years on 1 March 2046, a common year: the last day is 28 February.
        self.assertEqual(r.date_carriere, date(2046, 2, 28))


class SuspensionTests(Base):
    def test_an_ended_disponibilite_pushes_the_career_date(self):
        agent = self.attache.agent
        row = self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        self.reprendre(row, date(2022, 1, 1))
        # 731 days not counted: the reference date moves to 1 January 2017.
        self.assertEqual(self.prevue(agent).date_carriere, date(2046, 12, 31))

    def test_a_detachement_does_not(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent, type_suspension=self.deta)
        self.assertEqual(self.prevue(agent).date_carriere, date(2044, 12, 31))

    def test_a_stopped_career_gives_the_age_only(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent)
        r = self.prevue(agent)
        self.assertEqual((r.date, r.motif, r.date_carriere, r.carriere_suspendue),
                         (date(2049, 12, 31), Motif.AGE, None, True))  # fmt: skip

    def test_a_pending_suspension_changes_nothing(self):
        agent = self.attache.agent
        self.saisir(date(2020, 1, 1), date(2021, 12, 31), agent=agent, statut=S.SOUMISE)
        self.assertEqual(self.prevue(agent).date_carriere, date(2044, 12, 31))


class IncompleteTests(Base):
    def test_without_a_validated_contract(self):
        r = self.prevue(self.agent("Sans contrat"))
        self.assertEqual((r.date, r.motif, r.date_carriere, r.donnees_incompletes),
                         (date(2049, 12, 31), Motif.AGE, None, True))  # fmt: skip

    def test_after_the_last_contract(self):
        agent = self.agent("Temporaire")
        Contrat.objects.create(agent=agent, type_contrat=self.cdd(), date_debut=D2015,
                               date_fin=date(2023, 12, 31))  # fmt: skip
        r = self.prevue(agent)
        self.assertEqual((r.date_carriere, r.donnees_incompletes), (None, True))

    def test_hired_on_a_later_day(self):
        agent = self.agent("Futur")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2025, 3, 1))
        r = self.prevue(agent)
        self.assertEqual((r.date_carriere, r.donnees_incompletes), (date(2055, 2, 28), False))


class ExitTests(Base):
    def test_out_of_service_is_not_forecast(self):
        self.sortir(date(2024, 12, 31))
        self.assertIsNone(self.prevue(self.attache.agent))

    def test_on_the_last_day_still_forecast(self):
        self.sortir(JOUR)
        self.assertEqual(self.prevue(self.attache.agent).date_sortie, JOUR)

    def test_a_future_exit_is_shown(self):
        self.sortir(date(2025, 6, 30))
        self.assertEqual(self.prevue(self.attache.agent).date_sortie, date(2025, 6, 30))

    def test_pending_or_rejected_exits_change_nothing(self):
        for user, statut in ((self.attache, S.SOUMISE), (self.juriste, S.REJETEE)):
            with self.subTest(statut):
                self.sortir(date(2024, 6, 30), agent=user.agent, statut=statut)
                r = self.prevue(user.agent)
                self.assertEqual((r.date, r.date_sortie), (date(2044, 12, 31), None))

    def test_overdue_without_exit(self):
        self.ne_le(self.attache.agent, date(1959, 6, 15))
        r = self.prevue(self.attache.agent)
        self.assertEqual((r.date, r.marque), (date(2024, 6, 14), EN_RETARD))


class MarkTests(Base):
    def test_the_boundaries(self):
        cases = [
            (date(2024, 12, 31), EN_RETARD),
            (JOUR, "3"),
            (date(2025, 4, 1), "3"),
            (date(2025, 4, 2), "6"),
            (date(2025, 7, 1), "6"),
            (date(2025, 7, 2), "12"),
            (date(2026, 1, 1), "12"),
            (date(2026, 1, 2), None),
        ]
        for prevue, attendue in cases:
            with self.subTest(prevue):
                self.assertEqual(marque(prevue, JOUR), attendue)


class ParameterTests(Base):
    def test_today_values_not_a_later_one(self):
        Parametre.objects.create(cle=Cle.AGE_RETRAITE, valeur=65, date_ouverture=D2015,
                                 date_fermeture=date(2030, 1, 1))  # fmt: skip
        Parametre.objects.create(cle=Cle.AGE_RETRAITE, valeur=67, date_ouverture=date(2030, 1, 1))
        Parametre.objects.create(cle=Cle.DUREE_CARRIERE, valeur=30, date_ouverture=D2015)
        self.assertEqual(Seuils.au(JOUR), SEUILS)
        self.ne_le(self.attache.agent, date(1966, 6, 15))
        prevue = retraite_prevue(Agent.objects.get(pk=self.attache.agent.pk), JOUR)
        self.assertEqual(prevue.date_age, date(2031, 6, 14))

    def test_a_missing_parameter_in_french(self):
        with self.assertRaisesMessage(ParametreManquant, "Âge de la retraite"):
            Seuils.au(JOUR)
