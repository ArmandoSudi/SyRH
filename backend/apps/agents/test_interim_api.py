"""The interim API. See specs/2026-12-01-interim-assignments (D3, D13, D14)."""

from datetime import date, timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.validations import circuit, services

from .carriere_views import INTERIM_EN_VALIDATION, PAS_UN_INTERIM
from .models import DECISION_REQUISE_INTERIM, INTERIM_NIVEAU, Interim
from .test_access import member
from .test_interim_validation import Base

DEBUT_SCRIPT = date(2024, 1, 1)


class ApiBase(Base):
    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, agent=None, pk=None):
        base = f"/api/agents/{(agent or self.juriste.agent).pk}/interims/"
        return f"{base}{pk}/" if pk else base

    def nouveau(self, **extra):
        data = {
            "unite": self.bcar.pk,
            "fonction": self.f_cb.pk,
            "date_debut": "2026-03-01",
            "date_fin": "2026-03-31",
            "reference_decision": "DEC/INT/4",
            "date_decision": "2026-02-10",
            **extra,
        }
        return self.api(self.attache).post(self.url(), data, format="json")


class CreateTests(ApiBase):
    def test_opens_its_draft_with_the_replaced_holder(self):
        response = self.nouveau()
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual(body["role"], "assure")
        self.assertEqual((body["titulaire_remplace"], body["titulaire_nom"]),
                         (self.chef_bureau.agent.pk, "chef_bureau"))  # fmt: skip
        self.assertEqual((body["operation"]["type_operation"], body["operation"]["statut"]),
                         ("interim", "brouillon"))  # fmt: skip
        self.assertFalse(body["en_cours"])

    def test_the_replaced_holder_is_not_writable(self):
        body = self.nouveau(titulaire_remplace=self.directeur.agent.pk).json()
        self.assertEqual(body["titulaire_remplace"], self.chef_bureau.agent.pk)

    def test_errors_in_french_on_their_fields(self):
        missing = self.nouveau(reference_decision="", date_decision=None)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json()["reference_decision"],
                         [DECISION_REQUISE_INTERIM.format(champ="référence")])  # fmt: skip
        attache = self.nouveau(fonction=self.f_atb.pk)
        self.assertEqual(attache.json()["fonction"], [INTERIM_NIVEAU])
        self.nouveau()
        overlap = self.nouveau(date_debut="2026-03-15", date_fin="2026-04-15")
        self.assertIn("date_debut", overlap.json())


class ListTests(ApiBase):
    def test_holder_and_replaced_holder_see_it_with_their_role(self):
        pk = self.nouveau().json()["id"]
        mine = self.api(self.attache).get(self.url()).json()
        self.assertEqual([(r["id"], r["role"]) for r in mine], [(pk, "assure")])
        replaced = self.api(self.attache).get(self.url(self.chef_bureau.agent)).json()
        self.assertEqual([(r["id"], r["role"]) for r in replaced], [(pk, "remplace")])
        self.assertEqual(self.api(self.attache).get(self.url(self.directeur.agent)).json(), [])

    def test_newest_first_and_in_force_today(self):
        today = timezone.localdate()
        self.nouveau(date_debut="2025-01-01", date_fin="2025-01-31")
        Interim.objects.create(agent=self.juriste.agent, unite=self.scar, fonction=self.f_cs,
                               date_debut=today - timedelta(days=1),
                               date_fin=today + timedelta(days=1))  # fmt: skip
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual([r["unite_code"] for r in body], ["SCAR", "BCAR"])
        self.assertEqual([r["en_cours"] for r in body], [True, False])


class HolderPreviewTests(ApiBase):
    def preview(self, agent=None, **params):
        query = {"unite": self.bcar.pk, "fonction": self.f_cb.pk, "date_debut": "2026-03-01",
                 **params}  # fmt: skip
        url = f"{self.url(agent)}titulaire/"
        return self.api(self.attache).get(url, query).json()

    def test_names_the_holder_or_a_vacant_post(self):
        body = self.preview()
        self.assertEqual(body["titulaire"]["nom"], "chef_bureau")
        self.assertIsNone(self.preview(unite=self.baut.pk)["titulaire"])

    def test_explains_a_refusal(self):
        self.assertEqual(self.preview(fonction=self.f_atb.pk)["message"], INTERIM_NIVEAU)
        own = self.preview(agent=self.chef_bureau.agent)
        self.assertIsNone(own["titulaire"])
        self.assertIn("lui-même", own["message"])

    def test_incomplete_query(self):
        self.assertEqual(self.preview(date_debut=""), {"titulaire": None, "message": None})


class SummaryTests(ApiBase):
    def test_the_detail_carries_the_interim_in_force_today(self):
        today = timezone.localdate()
        url = f"/api/agents/{self.juriste.agent.pk}/"
        self.assertIsNone(self.api(self.attache).get(url).json()["interim_actuel"])
        Interim.objects.create(agent=self.juriste.agent, unite=self.bcar, fonction=self.f_cb,
                               date_debut=today, date_fin=today + timedelta(days=3))  # fmt: skip
        interim = self.api(self.attache).get(url).json()["interim_actuel"]
        self.assertEqual(
            (interim["fonction_code"], interim["titulaire_nom"]), ("CB", "chef_bureau")
        )


class CorrectTests(ApiBase):
    def test_draft_and_rejected_corrected_submitted_frozen(self):
        pk = self.nouveau().json()["id"]
        ok = self.api(self.attache).patch(self.url(pk=pk),
                                          {"unite": self.scar.pk, "fonction": self.f_cs.pk},
                                          format="json")  # fmt: skip
        self.assertEqual(ok.status_code, 200, ok.json())
        self.assertEqual(ok.json()["titulaire_nom"], "chef_service")
        row = Interim.objects.get(pk=pk)
        self.decision(row)
        operation = services.soumettre(row.operation, self.attache)
        frozen = self.api(self.attache).patch(self.url(pk=pk), {"reference_decision": "X"},
                                              format="json")  # fmt: skip
        self.assertEqual(frozen.json(), {"non_field_errors": [INTERIM_EN_VALIDATION]})
        services.rejeter(operation, self.chef_bureau, "Mauvaises dates.")
        again = self.api(self.attache).patch(self.url(pk=pk), {"date_fin": "2026-03-20"},
                                             format="json")  # fmt: skip
        self.assertEqual(again.status_code, 200, again.json())

    def test_rows_outside_the_workflow_are_not_corrected_here(self):
        row = Interim.objects.create(agent=self.juriste.agent, unite=self.bcar,
                                     fonction=self.f_cb, date_debut=DEBUT_SCRIPT,
                                     date_fin=DEBUT_SCRIPT)  # fmt: skip
        response = self.api(self.attache).patch(self.url(pk=row.pk), {"date_fin": "2024-02-01"},
                                                format="json")  # fmt: skip
        self.assertEqual(response.json(), {"non_field_errors": [PAS_UN_INTERIM]})

    def test_only_from_the_holders_record(self):
        pk = self.nouveau().json()["id"]
        url = self.url(self.chef_bureau.agent, pk)
        response = self.api(self.attache).patch(url, {"date_fin": "2026-03-20"}, format="json")
        self.assertEqual(response.status_code, 404)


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

    def test_the_author_cannot_validate(self):
        row = Interim.objects.get(pk=self.nouveau().json()["id"])
        self.decision(row)
        operation = services.soumettre(row.operation, self.attache)
        validateurs = circuit.validateurs(operation.auteur, timezone.localdate())
        self.assertEqual([u.username for u in validateurs], ["chef_bureau"])

    def test_audited_with_the_author(self):
        pk = self.nouveau().json()["id"]
        self.api(self.attache).patch(self.url(pk=pk), {"reference_decision": "DEC/INT/5"},
                                     format="json")  # fmt: skip
        rows = EntreeAudit.objects.filter(table__model="interim", objet_id=pk)
        expected = {("creation", self.attache.pk), ("modification", self.attache.pk)}
        self.assertEqual(set(rows.values_list("action", "auteur")), expected)
