"""What a validated exit changes. See specs/2026-12-02-exit (D7 to D11)."""

from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.authentication import COMPTE_SORTI
from apps.validations import circuit, services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation

from .durees import anciennete_au
from .models import (
    APRES_SORTIE,
    Affectation,
    Agent,
    Enfant,
    StatutAgent,
    Suspension,
    titulaire_du_poste,
)
from .test_sortie_agent import Base


def noms(users) -> list[str]:
    return [u.username for u in users]


class EffetsBase(Base):
    def setUp(self):
        self.jour = timezone.localdate()
        self.hier = self.jour - timedelta(days=1)

    def frais(self, user):
        return Agent.objects.get(pk=user.agent.pk)

    def statut(self, user, jour=None):
        jour = jour or self.jour
        annote = Agent.objects.with_statut(jour).get(pk=user.agent.pk).statut
        self.assertEqual(self.frais(user).statut_au(jour), annote)
        return annote


class EntriesTests(EffetsBase):
    def test_nothing_after_a_pending_or_validated_exit(self):
        for user, statut in ((self.attache, S.BROUILLON), (self.juriste, S.VALIDEE)):
            with self.subTest(statut):
                self.sortir(date(2025, 6, 30), agent=user.agent, statut=statut)
                message = APRES_SORTIE.format(jour="30/06/2025", motif="retraite")
                rows = [
                    (Affectation(agent=user.agent, unite=self.baut, fonction=self.f_atb,
                                 date_effet=date(2025, 7, 1)), "date_effet"),
                    (Enfant(agent=user.agent, nom="Après", prenom="X", sexe="F",
                            date_naissance=date(2025, 8, 1), lieu_naissance="K"), "date_naissance"),
                    (Suspension(agent=user.agent, type_suspension=self.deta,
                                date_debut=date(2025, 7, 1), date_fin=date(2025, 12, 31)),
                     "date_debut"),
                ]  # fmt: skip
                for row, champ in rows:
                    with self.assertRaises(ValidationError) as caught:
                        row.full_clean()
                    self.assertIn(message, caught.exception.message_dict[champ])

    def test_a_rejected_exit_does_not_block_and_earlier_entries_are_fine(self):
        self.sortir(date(2025, 6, 30), statut=S.REJETEE)
        Affectation(agent=self.attache.agent, unite=self.baut, fonction=self.f_atb,
                    date_effet=date(2025, 7, 1)).full_clean()  # fmt: skip
        self.sortir(date(2025, 6, 30), agent=self.juriste.agent)
        before = Affectation(agent=self.juriste.agent, unite=self.baut, fonction=self.f_atb,
                             date_effet=date(2025, 6, 1))  # fmt: skip
        before.full_clean()


class StatusTests(EffetsBase):
    def test_sorti_from_the_day_after_ahead_of_every_status(self):
        self.saisir(date(2024, 1, 1), date(2025, 12, 31), agent=self.attache.agent)
        self.sortir(self.hier)
        self.assertEqual(self.statut(self.attache, self.hier), StatutAgent.EN_DISPONIBILITE)
        self.assertEqual(self.statut(self.attache), StatutAgent.SORTI)
        sortis = Agent.objects.with_statut(self.jour).filter(statut=StatutAgent.SORTI)
        self.assertEqual(list(sortis), [self.attache.agent])

    def test_a_pending_exit_changes_nothing(self):
        self.sortir(self.hier, statut=S.SOUMISE)
        self.assertEqual(self.statut(self.attache), StatutAgent.ACTIF)
        self.assertTrue(self.frais(self.attache).beneficie_au(self.jour))


class CircuitTests(EffetsBase):
    def test_off_the_circuit_and_post_freed(self):
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_bureau"])
        self.sortir(self.hier, agent=self.chef_bureau.agent)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_service"])
        self.assertIsNone(titulaire_du_poste(self.bcar.pk, self.f_cb, self.jour))

    def test_an_exited_agent_cannot_submit(self):
        self.sortir(self.hier)
        operation = self.operation(
            self.attache, TypeOperation.MUTATION, agent=self.frais(self.juriste)
        )
        self.assertIsNone(circuit.poste(self.attache, self.jour))
        with self.assertRaises(ValidationError):
            services.soumettre(operation, self.attache)


class BenefitsTests(EffetsBase):
    def test_no_benefits_and_seniority_stops(self):
        self.sortir(date(2025, 6, 30))
        agent = self.frais(self.attache)
        self.assertFalse(agent.beneficie_au(self.jour))
        self.assertTrue(agent.beneficie_au(date(2025, 6, 30)))
        a = anciennete_au(agent, date(2026, 6, 30))
        self.assertEqual((a[:3], a.prochaine_annuite), ((10, 6, 0), None))


class SignInTests(EffetsBase):
    def setUp(self):
        super().setUp()
        for user in (self.attache, self.juriste):
            user.set_password("x-secret-1")
            user.save()

    def login(self, username):
        return APIClient().post("/api/auth/login/", {"username": username,
                                "password": "x-secret-1"}, format="json")  # fmt: skip

    def test_refused_from_the_day_after_a_validated_exit(self):
        self.assertEqual(self.login("attache").status_code, 200)
        self.sortir(self.jour, agent=self.juriste.agent)  # still in service today
        self.assertEqual(self.login("juriste").status_code, 200)
        self.sortir(self.hier)
        response = self.login("attache")
        self.assertEqual(response.status_code, 400)
        message = COMPTE_SORTI.format(jour=self.hier.strftime("%d/%m/%Y"))
        self.assertEqual(response.json()["non_field_errors"], [message])

    def test_an_open_session_is_refused(self):
        client = APIClient()
        client.force_login(self.attache)
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)
        self.sortir(self.hier)
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)
