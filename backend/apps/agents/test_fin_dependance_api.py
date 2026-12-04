"""The end of dependant status API and the children's deadlines. See
specs/2026-11-27-end-of-dependant-status (D11, D12, D14)."""

from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.referentiels.models import Cle, Parametre
from apps.validations import services
from apps.validations.testing import D2015

from .models import FIN_DEJA, FIN_MOTIF_ENFANT, FinDependance
from .test_access import member
from .test_fin_dependance_validation import Base

M = FinDependance.Motif


class FinDependanceApiTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.attache.groups.add(Group.objects.get(name="Administration du personnel"))

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def url(self):
        return f"/api/agents/{self.parent.pk}/fins-dependance/"

    def data(self, **values):
        return {"enfant": self.enfant.pk, "motif": "mariage_enfant", "date_fin": "2024-03-01",
                **values}  # fmt: skip

    def test_record_opens_a_draft(self):
        response = self.api(self.attache).post(self.url(), self.data(), format="json")
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["motif_libelle"], body["operation"]["statut"]),
                         ("Mariage de l'enfant", "brouillon"))  # fmt: skip
        row = FinDependance.objects.get()
        self.assertEqual((row.cree_par, row.operation.type_operation),
                         (self.attache, "fin_dependance"))  # fmt: skip

    def test_who_may_record(self):
        for name in ("Gestion de carrière", "Rémunération", "Social", "Direction RH"):
            with self.subTest(name):
                user = member(f"u-{name}", name)
                self.assertEqual(self.api(user).post(self.url(), self.data(), format="json")
                                 .status_code, 403)  # fmt: skip
        chef = member("chef-adm", "Chef de service — Administration du personnel")
        self.assertEqual(self.api(chef).post(self.url(), self.data(), format="json").status_code,
                         201)  # fmt: skip

    def test_refusals_on_their_fields(self):
        bad = self.api(self.attache).post(self.url(), self.data(motif="divorce"), format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.json()["motif"], [FIN_MOTIF_ENFANT])
        self.api(self.attache).post(self.url(), self.data(), format="json")
        twice = self.api(self.attache).post(self.url(), self.data(motif="deces"), format="json")
        self.assertEqual(twice.json()["enfant"], [FIN_DEJA])
        futur = self.api(self.attache).post(
            self.url(), self.data(conjoint=self.epouse.pk, enfant=None, motif="deces",
                                  date_fin="2099-01-01"), format="json"
        )  # fmt: skip
        self.assertIn("date_fin", futur.json())

    def test_correct_a_draft_then_a_rejected_end_not_a_submitted_one(self):
        body = self.api(self.attache).post(self.url(), self.data(), format="json").json()
        detail = f"{self.url()}{body['id']}/"
        ok = self.api(self.attache).patch(detail, {"date_fin": "2024-04-01"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.json())
        row = FinDependance.objects.get()
        self.acte(row, "AMA")
        operation = services.soumettre(row.operation, self.attache)
        refused = self.api(self.attache).patch(detail, {"date_fin": "2024-05-01"}, format="json")
        self.assertEqual(refused.status_code, 400)
        services.rejeter(operation, self.chef_bureau, "La date du mariage est fausse.")
        ok = self.api(self.attache).patch(detail, {"date_fin": "2024-05-01"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.json())

    def test_the_detail_carries_the_ends(self):
        detail = f"/api/agents/{self.parent.pk}/"
        body = self.api(self.attache).get(detail).json()
        self.assertIsNone(body["conjoints"][0]["fin"])
        self.assertIsNone(body["enfants"][0]["date_limite"])  # no age limit set
        Parametre.objects.create(cle=Cle.AGE_LIMITE_ENFANT, valeur=25, date_ouverture=D2015)
        self.api(self.attache).post(self.url(), self.data(), format="json")
        for user in (self.attache, member("social", "Social")):
            body = self.api(user).get(detail).json()
            fin = body["enfants"][0]["fin"]
            self.assertEqual((fin["motif"], fin["operation"]["statut"]),
                             ("mariage_enfant", "brouillon"))  # fmt: skip
            self.assertEqual(body["enfants"][0]["date_limite"], "2035-01-01")
        events = self.api(self.attache).get(f"/api/agents/{self.parent.pk}/evenements/").json()
        event = next(e for e in events if e["modele"] == "findependance")
        self.assertEqual((event["details"]["lien"], event["details"]["motif_libelle"]),
                         ("Fille", "Mariage de l'enfant"))  # fmt: skip
