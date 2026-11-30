"""Who validates: the author's superiors. See specs/2026-11-26-validation-workflow (D1 to D5)."""

from datetime import date

from django.utils import timezone

from apps.agents.models import Affectation

from . import circuit
from .testing import Hierarchie

TODAY = timezone.localdate()


def noms(users):
    return [u.username for u in users]


class RoutingTests(Hierarchie):
    def test_each_level_goes_to_the_next_one_up(self):
        self.assertEqual(noms(circuit.validateurs(self.attache, TODAY)), ["chef_bureau"])
        self.assertEqual(noms(circuit.validateurs(self.chef_bureau, TODAY)), ["chef_service"])
        self.assertEqual(noms(circuit.validateurs(self.chef_service, TODAY)), ["directeur"])

    def test_a_vacant_level_is_skipped(self):
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, TODAY)), ["chef_service"])

    def test_a_function_without_level_counts_as_attache(self):
        self.assertEqual(circuit.niveau(self.f_jur), 1)
        self.assertEqual(noms(circuit.validateurs(self.juriste, TODAY)), ["chef_bureau"])

    def test_two_holders_of_one_level_are_both_validators(self):
        self.personne("chef_bureau_2", self.bcar, self.f_cb)
        self.assertEqual(
            noms(circuit.validateurs(self.attache, TODAY)), ["chef_bureau", "chef_bureau_2"]
        )

    def test_a_superior_without_account_is_skipped(self):
        bureau = self.baut
        self.personne("sans_compte", bureau, self.f_cb, user=False)
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, TODAY)), ["chef_service"])

    def test_an_inactive_account_is_skipped(self):
        self.chef_bureau.is_active = False
        self.chef_bureau.save()
        self.assertEqual(noms(circuit.validateurs(self.attache, TODAY)), ["chef_service"])

    def test_the_directeur_and_the_unassigned_have_no_validator(self):
        self.assertEqual(circuit.validateurs(self.directeur, TODAY), [])
        sans_agent = type(self.attache).objects.create_user("sans_agent")
        self.assertEqual(circuit.validateurs(sans_agent, TODAY), [])
        sans_poste = type(self.attache).objects.create_user("sans_poste", agent=self.agent())
        self.assertEqual(circuit.validateurs(sans_poste, TODAY), [])

    def test_a_new_assignment_reroutes(self):
        # The chef de bureau moves to BAUT: BCAR's attaché now goes to the chef de service,
        # BAUT's to the chef de bureau.
        Affectation.objects.create(agent=self.chef_bureau.agent, unite=self.baut,
                                   fonction=self.f_cb, date_effet=date(2020, 1, 1))  # fmt: skip
        self.assertEqual(noms(circuit.validateurs(self.attache, TODAY)), ["chef_service"])
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, TODAY)), ["chef_bureau"])
        # On a day before the move, the old circuit.
        self.assertEqual(noms(circuit.validateurs(self.attache, date(2019, 6, 1))), ["chef_bureau"])

    def test_approvers_are_the_directeurs_above(self):
        for user in (self.attache, self.chef_bureau, self.chef_service):
            self.assertEqual(noms(circuit.approbateurs(user, TODAY)), ["directeur"])
        self.assertEqual(circuit.approbateurs(self.directeur, TODAY), [])
