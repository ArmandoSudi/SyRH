"""What a validated suspension changes. See specs/2026-12-01-suspensions (D13 to D17)."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.validations import circuit, services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation

from .models import Affectation, Agent, Interim, StatutAgent, titulaire_du_poste
from .test_suspensions import Base


def noms(users) -> list[str]:
    return [u.username for u in users]


class EffetsBase(Base):
    def setUp(self):
        self.jour = timezone.localdate()
        self.debut = self.jour - timedelta(days=10)
        self.fin = self.jour + timedelta(days=100)

    def suspendre(self, user, statut=S.VALIDEE, type_suspension=None):
        return self.saisir(self.debut, self.fin, agent=user.agent, statut=statut,
                           type_suspension=type_suspension)  # fmt: skip

    def statut(self, user, jour=None):
        jour = jour or self.jour
        agent = Agent.objects.get(pk=user.agent.pk)
        annote = Agent.objects.with_statut(jour).get(pk=agent.pk).statut
        self.assertEqual(agent.statut_au(jour), annote)
        return annote


class StatusTests(EffetsBase):
    def test_kind_status_past_the_end_and_back_from_the_reprise(self):
        row = self.suspendre(self.juriste)
        self.assertEqual(self.statut(self.juriste, self.debut - timedelta(days=1)),
                         StatutAgent.ACTIF)  # fmt: skip
        self.assertEqual(self.statut(self.juriste), StatutAgent.EN_DISPONIBILITE)
        apres = self.fin + timedelta(days=30)
        self.assertEqual(self.statut(self.juriste, apres), StatutAgent.EN_DISPONIBILITE)
        reprise = self.reprendre(row, self.fin + timedelta(days=5))
        self.assertEqual(self.statut(self.juriste, apres), StatutAgent.ACTIF)
        self.assertEqual(self.statut(self.juriste, reprise.date_reprise - timedelta(days=1)),
                         StatutAgent.EN_DISPONIBILITE)  # fmt: skip

    def test_detachement_and_the_list_filter(self):
        self.suspendre(self.juriste, type_suspension=self.deta)
        self.assertEqual(self.statut(self.juriste), StatutAgent.DETACHE)
        found = Agent.objects.with_statut(self.jour).filter(statut=StatutAgent.DETACHE)
        self.assertEqual(list(found), [self.juriste.agent])

    def test_pending_or_rejected_change_nothing(self):
        for user, statut in ((self.juriste, S.BROUILLON), (self.attache_baut, S.SOUMISE),
                             (self.attache, S.REJETEE)):  # fmt: skip
            with self.subTest(statut):
                self.suspendre(user, statut)
                self.assertEqual(self.statut(user), StatutAgent.ACTIF)
                self.assertTrue(Agent.objects.get(pk=user.agent.pk).beneficie_au(self.jour))

    def test_a_pending_reprise_does_not_end_it(self):
        row = self.suspendre(self.juriste)
        self.reprendre(row, self.jour - timedelta(days=1), statut=S.SOUMISE)
        self.assertEqual(self.statut(self.juriste), StatutAgent.EN_DISPONIBILITE)

    def test_no_benefit_while_suspended(self):
        self.suspendre(self.juriste)
        agent = Agent.objects.get(pk=self.juriste.agent.pk)
        self.assertFalse(agent.beneficie_au(self.jour))
        self.assertTrue(agent.beneficie_au(self.debut - timedelta(days=1)))


class CircuitTests(EffetsBase):
    def test_a_suspended_chef_neither_validates_nor_approves_then_comes_back(self):
        entry = services.soumettre(
            self.operation(self.attache, TypeOperation.MUTATION, agent=self.agent("Cible")),
            self.attache,
        )
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_bureau"])
        row = self.suspendre(self.chef_bureau)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_service"])
        with self.assertRaises(PermissionDenied):
            services.valider(entry, self.chef_bureau)
        self.reprendre(row, self.jour)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_bureau"])

    def test_a_suspended_directeur_does_not_approve(self):
        self.suspendre(self.directeur)
        self.assertEqual(circuit.approbateurs(self.attache, self.jour), [])

    def test_a_suspended_agent_cannot_submit(self):
        self.suspendre(self.attache)
        operation = self.operation(self.attache, TypeOperation.MUTATION, agent=self.agent("C"))
        self.assertIsNone(circuit.poste(self.attache, self.jour))
        with self.assertRaises(ValidationError):
            services.soumettre(operation, self.attache)

    def test_a_suspended_interim_holder_does_not_validate(self):
        Interim.objects.create(agent=self.juriste.agent, unite=self.bcar, fonction=self.f_cb,
                               date_debut=self.debut, date_fin=self.fin)  # fmt: skip
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["juriste"])
        self.suspendre(self.juriste)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_service"])


class PostTests(EffetsBase):
    def test_a_suspended_holder_frees_the_post(self):
        self.assertEqual(titulaire_du_poste(self.bcar.pk, self.f_cb, self.jour).agent,
                         self.chef_bureau.agent)  # fmt: skip
        self.suspendre(self.chef_bureau)
        self.assertIsNone(titulaire_du_poste(self.bcar.pk, self.f_cb, self.jour))
        appointment = Affectation(agent=self.juriste.agent, unite=self.bcar, fonction=self.f_cb,
                                  date_effet=self.jour, reference_decision="DEC/M/1",
                                  date_decision=self.debut)  # fmt: skip
        appointment.circuit = True
        appointment.full_clean()

    def test_an_interim_of_that_post_is_vacant(self):
        self.suspendre(self.chef_bureau)
        interim = Interim(agent=self.juriste.agent, unite=self.bcar, fonction=self.f_cb,
                          date_debut=self.jour, date_fin=self.fin)  # fmt: skip
        interim.full_clean()
        interim.save()
        self.assertIsNone(interim.titulaire_remplace)
