"""The classification change API. See specs/2026-12-01-promotions (D12 to D14)."""

from datetime import date

from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import TypeOperation

from .classement_views import EN_VALIDATION, PAS_UN_CHANGEMENT
from .models import DECISION_REQUISE, Classement
from .test_access import member
from .test_promotion_validation import Base


class ApiBase(Base):
    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, pk=None):
        base = f"/api/agents/{self.promu.pk}/classements/"
        return f"{base}{pk}/" if pk else base

    def promotion(self, **extra):
        data = {
            "echelon": self.at1e1.pk,
            "date_effet": "2023-01-01",
            "reference_decision": "DEC/2023/1",
            "date_decision": "2023-01-10",
            **extra,
        }
        return self.api(self.attache).post(self.url(), data, format="json")


class CreateTests(ApiBase):
    def test_a_promotion_opens_its_draft(self):
        response = self.promotion()
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual(body["genre"], "promotion")
        self.assertEqual(body["precedent"]["grade_code"], "AT2")
        self.assertEqual(body["reference_decision"], "DEC/2023/1")
        self.assertEqual(body["operation"]["statut"], "brouillon")
        self.assertEqual(body["operation"]["type_operation"], "promotion")
        self.assertEqual(body["operation"]["auteur"], self.attache.pk)

    def test_errors_on_their_fields_in_french(self):
        response = self.promotion(reference_decision="", date_decision=None)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["reference_decision"], [DECISION_REQUISE.format(champ="référence")]
        )
        lower = self.api(self.attache).post(
            self.url(), {"echelon": self.at2e1.pk, "date_effet": "2023-01-01"}, format="json"
        )
        self.assertIn("echelon", lower.json())
        self.assertFalse(Classement.objects.filter(date_effet=date(2023, 1, 1)).exists())

    def test_the_history_newest_first(self):
        self.promotion()
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual([row["grade_code"] for row in body], ["AT1", "AT2"])
        self.assertEqual([row["genre"] for row in body], ["promotion", None])
        self.assertIsNone(body[1]["operation"])


class CorrectTests(ApiBase):
    def test_correct_a_draft_and_switch_its_kind(self):
        pk = self.promotion().json()["id"]
        response = self.api(self.attache).patch(
            self.url(pk), {"echelon": self.at2e2.pk}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["genre"], "avancement")
        self.assertEqual(Classement.objects.get(pk=pk).operation.type_operation,
                         TypeOperation.AVANCEMENT)  # fmt: skip

    def test_frozen_once_submitted_correctable_once_rejected(self):
        pk = (
            self.api(self.attache)
            .post(self.url(), {"echelon": self.at2e2.pk, "date_effet": "2023-01-01"}, format="json")
            .json()["id"]
        )
        operation = services.soumettre(Classement.objects.get(pk=pk).operation, self.attache)
        refused = self.api(self.attache).patch(self.url(pk), {"date_effet": "2023-02-01"},
                                               format="json")  # fmt: skip
        self.assertEqual(refused.json(), {"non_field_errors": [EN_VALIDATION]})
        services.rejeter(operation, self.chef_bureau, "Mauvaise date d'effet.")
        ok = self.api(self.attache).patch(self.url(pk), {"date_effet": "2023-02-01"},
                                          format="json")  # fmt: skip
        self.assertEqual(ok.status_code, 200, ok.json())
        self.assertEqual(ok.json()["operation"]["dernier_motif"], "Mauvaise date d'effet.")

    def test_the_hiring_row_is_not_corrected_here(self):
        response = self.api(self.attache).patch(
            self.url(self.embauche.pk), {"date_effet": "2018-02-01"}, format="json"
        )
        self.assertEqual(response.json(), {"non_field_errors": [PAS_UN_CHANGEMENT]})


class AccessTests(ApiBase):
    def test_only_gestion_de_carriere_writes(self):
        for name in ("Administration du personnel", "Rémunération", "Social", "Formation",
                     "Direction RH", "Auditeur"):  # fmt: skip
            with self.subTest(name):
                user = member(f"u-{name}", name)
                response = self.api(user).post(self.url(), {}, format="json")
                self.assertEqual(response.status_code, 403)
        chef = member("chef-car", "Chef de service — Gestion de carrière")
        self.assertEqual(self.api(chef).post(self.url(), {}, format="json").status_code, 400)

    def test_readers_of_the_record_read_the_history(self):
        for name in ("Administration du personnel", "Direction RH", "Auditeur"):
            with self.subTest(name):
                user = member(f"r-{name}", name)
                self.assertEqual(self.api(user).get(self.url()).status_code, 200)
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_entries_are_audited_with_their_author(self):
        pk = self.promotion().json()["id"]
        self.api(self.attache).patch(self.url(pk), {"reference_decision": "DEC/2023/2"},
                                     format="json")  # fmt: skip
        actions = EntreeAudit.objects.filter(table__model="classement", objet_id=pk)
        expected = {("creation", self.attache.pk), ("modification", self.attache.pk)}
        self.assertEqual(set(actions.values_list("action", "auteur")), expected)
