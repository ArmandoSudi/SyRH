"""The children's API. See specs/2026-11-27-children (D11, D12)."""

from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.validations import services

from .models import ENFANT_DOUBLON, Enfant
from .test_access import member
from .test_enfant_validation import Base


class EnfantApiTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # The attaché of the circuit enters dependants for this test.
        cls.attache.groups.add(Group.objects.get(name="Administration du personnel"))

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def url(self, agent=None):
        return f"/api/agents/{(agent or self.parent).pk}/enfants/"

    DATA = {"nom": "Mbuyi", "postnom": "Kanku", "prenom": "Grâce", "sexe": "F",
            "date_naissance": "2016-02-03", "lieu_naissance": "Kinshasa"}  # fmt: skip

    def test_add_opens_a_draft(self):
        response = self.api(self.attache).post(self.url(), self.DATA, format="json")
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["prenom"], body["sexe"]), ("Grâce", "F"))
        self.assertEqual(body["operation"]["statut"], "brouillon")
        row = Enfant.objects.get()
        self.assertEqual((row.cree_par, row.operation.type_operation), (self.attache, "naissance"))

    def test_who_may_add(self):
        for name in ("Gestion de carrière", "Rémunération", "Social", "Direction RH"):
            with self.subTest(name):
                user = member(f"u-{name}", name)
                self.assertEqual(self.api(user).post(self.url(), self.DATA, format="json")
                                 .status_code, 403)  # fmt: skip
        chef = member("chef-adm", "Chef de service — Administration du personnel")
        self.assertEqual(self.api(chef).post(self.url(), self.DATA, format="json").status_code, 201)

    def test_refusals_on_their_fields(self):
        self.api(self.attache).post(self.url(), self.DATA, format="json")
        autre = self.agent("Autre parent")
        twice = self.api(self.attache).post(self.url(autre), self.DATA, format="json")
        self.assertEqual(twice.status_code, 400)
        self.assertEqual(
            twice.json()["nom"], [ENFANT_DOUBLON.format(matricule=self.parent.matricule)]
        )
        futur = {**self.DATA, "prenom": "Futur", "date_naissance": "2099-01-01"}
        bad = self.api(self.attache).post(self.url(), futur, format="json")
        self.assertIn("date_naissance", bad.json())
        missing = self.api(self.attache).post(self.url(), {}, format="json").json()
        self.assertTrue({"nom", "sexe", "date_naissance", "lieu_naissance"} <= set(missing))

    def test_correct_a_draft_then_a_rejected_child_not_a_submitted_one(self):
        body = self.api(self.attache).post(self.url(), self.DATA, format="json").json()
        detail = f"{self.url()}{body['id']}/"
        response = self.api(self.attache).patch(detail, {"prenom": "Grace"}, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        row = Enfant.objects.get()
        self.acte(row)
        operation = services.soumettre(row.operation, self.attache)
        refused = self.api(self.attache).patch(detail, {"prenom": "G"}, format="json")
        self.assertEqual(refused.status_code, 400)
        services.rejeter(operation, self.chef_bureau, "Le lieu de naissance est faux.")
        ok = self.api(self.attache).patch(detail, {"lieu_naissance": "Matadi"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.json())
        self.assertEqual(ok.json()["operation"]["statut"], "rejetee")
        self.assertEqual(services.soumettre(row.operation, self.attache).statut, "soumise")
        other = self.api(member("carriere", "Gestion de carrière")).patch(detail, {}, format="json")
        self.assertEqual(other.status_code, 403)

    def test_the_detail_carries_the_children_oldest_first(self):
        detail = f"/api/agents/{self.parent.pk}/"
        self.assertEqual(self.api(self.attache).get(detail).json()["enfants"], [])
        self.api(self.attache).post(self.url(), self.DATA, format="json")
        aine = {**self.DATA, "prenom": "Aîné", "sexe": "M", "date_naissance": "2012-01-01"}
        self.api(self.attache).post(self.url(), aine, format="json")
        for user in (self.attache, member("social", "Social")):
            body = self.api(user).get(detail).json()
            self.assertEqual([e["prenom"] for e in body["enfants"]], ["Aîné", "Grâce"])
            self.assertEqual(body["enfants"][0]["operation"]["statut"], "brouillon")
            self.assertGreaterEqual(body["enfants"][0]["age"], 13)
        events = self.api(self.attache).get(f"/api/agents/{self.parent.pk}/evenements/").json()
        naissance = next(e for e in events if e["modele"] == "enfant")
        self.assertEqual(naissance["evenement"], "naissance")
