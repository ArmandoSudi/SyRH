"""The circuit during an interim. See specs/2026-12-01-interim-assignments (D10 to D12)."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.agents.models import Interim

from . import circuit, services
from .models import Operation, TypeOperation
from .models import StatutOperation as S
from .testing import Hierarchie


def noms(users) -> list[str]:
    return [u.username for u in users]


class Base(Hierarchie):
    def setUp(self):
        self.jour = timezone.localdate()
        self.debut = self.jour - timedelta(days=1)
        self.fin = self.jour + timedelta(days=5)

    def interim(self, holder, unite, fonction, statut=None):
        """An interim from yesterday to five days on; validated when `statut` is None
        (a row outside the workflow counts as validated)."""
        row = Interim.objects.create(agent=holder.agent, unite=unite, fonction=fonction,
                                     date_debut=self.debut, date_fin=self.fin)  # fmt: skip
        if statut is not None:
            row.operation = self.operation(self.attache, TypeOperation.INTERIM, holder.agent,
                                           statut=statut)  # fmt: skip
            row.save(update_fields=["operation"])
        return row


class HandOverTests(Base):
    def test_the_interim_holder_validates_in_place_of_the_replaced_holder(self):
        entry = services.soumettre(
            self.operation(self.attache, agent=self.agent("Cible")), self.attache
        )
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["chef_bureau"])
        self.interim(self.juriste, self.bcar, self.f_cb)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.debut)), ["juriste"])
        self.assertEqual(noms(circuit.validateurs(self.attache, self.fin)), ["juriste"])
        lendemain = self.fin + timedelta(days=1)
        self.assertEqual(noms(circuit.validateurs(self.attache, lendemain)), ["chef_bureau"])
        veille = self.debut - timedelta(days=1)
        self.assertEqual(noms(circuit.validateurs(self.attache, veille)), ["chef_bureau"])
        with self.assertRaises(PermissionDenied):
            services.valider(entry, self.chef_bureau)
        self.assertEqual(services.valider(entry, self.juriste).statut, S.VALIDEE)

    def test_a_pending_or_rejected_interim_changes_nothing(self):
        row = self.interim(self.juriste, self.bcar, self.f_cb, S.BROUILLON)
        operations = Operation.objects.filter(pk=row.operation_id)
        for statut in (S.BROUILLON, S.SOUMISE, S.A_APPROUVER, S.REJETEE):
            with self.subTest(statut):
                operations.update_audited(None, statut=statut)
                self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)),
                                 ["chef_bureau"])  # fmt: skip
        operations.update_audited(None, statut=S.VALIDEE)
        self.assertEqual(noms(circuit.validateurs(self.attache, self.jour)), ["juriste"])

    def test_a_vacant_post_is_filled(self):
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, self.jour)),
                         ["chef_service"])  # fmt: skip
        self.interim(self.juriste, self.baut, self.f_cb)
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, self.jour)), ["juriste"])

    def test_an_interim_directeur_approves(self):
        self.assertEqual(noms(circuit.approbateurs(self.attache, self.jour)), ["directeur"])
        self.interim(self.chef_service, self.drh, self.f_dir)
        self.assertEqual(noms(circuit.approbateurs(self.attache, self.jour)), ["chef_service"])

    def test_other_units_are_untouched(self):
        self.interim(self.juriste, self.bcar, self.f_cb)
        self.assertEqual(noms(circuit.validateurs(self.chef_bureau, self.jour)), ["chef_service"])


class AuthorTests(Base):
    def test_the_interim_holder_as_author_goes_to_the_next_superior(self):
        self.interim(self.juriste, self.bcar, self.f_cb)
        self.assertEqual(noms(circuit.validateurs(self.juriste, self.jour)), ["chef_service"])

    def test_the_interim_holder_keeps_their_own_level(self):
        self.interim(self.attache_baut, self.bcar, self.f_cb)
        self.assertEqual(circuit.niveau_de(self.attache_baut, self.jour), 1)
        self.assertEqual(noms(circuit.validateurs(self.attache_baut, self.jour)),
                         ["chef_service"])  # fmt: skip
