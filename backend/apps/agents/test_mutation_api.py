"""The transfer API. See specs/2026-12-01-transfers (D13, D14)."""

from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.validations import services

from .carriere_views import MUTATION_EN_VALIDATION, PAS_UNE_MUTATION
from .models import AFFECTATION_INCHANGEE, DECISION_REQUISE_MUTATION, Affectation
from .test_access import member
from .test_mutation_validation import Base


class ApiBase(Base):
    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, agent=None, pk=None):
        base = f"/api/agents/{(agent or self.attache_baut.agent).pk}/affectations/"
        return f"{base}{pk}/" if pk else base

    def mutation(self, **extra):
        data = {
            "unite": self.bcar.pk,
            "fonction": self.f_atb.pk,
            "date_effet": "2026-03-01",
            "reference_decision": "DEC/2026/4",
            "date_decision": "2026-02-10",
            **extra,
        }
        return self.api(self.attache).post(self.url(), data, format="json")


class CreateTests(ApiBase):
    def test_a_transfer_opens_its_draft_with_its_label(self):
        response = self.mutation()
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["genre"], body["genre_libelle"]), ("mutation", "Mutation"))
        self.assertEqual(body["precedent"]["unite_code"], "BAUT")
        self.assertEqual(body["operation"]["type_operation"], "mutation")
        self.assertEqual(body["operation"]["statut"], "brouillon")

    def test_errors_in_french_on_their_fields(self):
        missing = self.mutation(reference_decision="", date_decision=None)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json()["reference_decision"],
                         [DECISION_REQUISE_MUTATION.format(champ="référence")])  # fmt: skip
        same = self.mutation(unite=self.baut.pk)
        self.assertEqual(same.json()["non_field_errors"], [AFFECTATION_INCHANGEE])
        held = self.mutation(fonction=self.f_cb.pk)
        self.assertIn("chef_bureau", held.json()["fonction"][0])

    def test_the_history_newest_first(self):
        self.mutation()
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual([row["unite_code"] for row in body], ["BCAR", "BAUT"])
        self.assertEqual([row["genre"] for row in body], ["mutation", None])


class CorrectTests(ApiBase):
    def test_draft_and_rejected_corrected_submitted_frozen(self):
        pk = self.mutation().json()["id"]
        ok = self.api(self.attache).patch(self.url(pk=pk), {"fonction": self.f_jur.pk},
                                          format="json")  # fmt: skip
        self.assertEqual(ok.json()["genre_libelle"], "Mutation et changement de fonction")
        row = Affectation.objects.get(pk=pk)
        self.decision(row)
        operation = services.soumettre(row.operation, self.attache)
        frozen = self.api(self.attache).patch(self.url(pk=pk), {"reference_decision": "X"},
                                              format="json")  # fmt: skip
        self.assertEqual(frozen.json(), {"non_field_errors": [MUTATION_EN_VALIDATION]})
        services.rejeter(operation, self.chef_bureau, "Mauvaise unité d'arrivée.")
        again = self.api(self.attache).patch(self.url(pk=pk), {"unite": self.scar.pk},
                                             format="json")  # fmt: skip
        self.assertEqual(again.status_code, 200, again.json())

    def test_the_first_assignment_is_not_corrected_here(self):
        first = Affectation.objects.filter(agent=self.attache_baut.agent).get()
        response = self.api(self.attache).patch(self.url(pk=first.pk), {"fonction": self.f_jur.pk},
                                                format="json")  # fmt: skip
        self.assertEqual(response.json(), {"non_field_errors": [PAS_UNE_MUTATION]})


class AccessTests(ApiBase):
    def test_only_gestion_de_carriere_writes(self):
        for name in ("Administration du personnel", "Rémunération", "Social", "Formation",
                     "Direction RH", "Auditeur"):  # fmt: skip
            with self.subTest(name):
                user = member(f"u-{name}", name)
                self.assertEqual(self.api(user).post(self.url(), {}, format="json").status_code,
                                 403)  # fmt: skip

    def test_readers_read_anonymous_refused(self):
        for name in ("Administration du personnel", "Auditeur"):
            with self.subTest(name):
                user = member(f"r-{name}", name)
                self.assertEqual(self.api(user).get(self.url()).status_code, 200)
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_audited_with_the_author(self):
        pk = self.mutation().json()["id"]
        self.api(self.attache).patch(self.url(pk=pk), {"reference_decision": "DEC/2026/5"},
                                     format="json")  # fmt: skip
        rows = EntreeAudit.objects.filter(table__model="affectation", objet_id=pk)
        expected = {("creation", self.attache.pk), ("modification", self.attache.pk)}
        self.assertEqual(set(rows.values_list("action", "auteur")), expected)
