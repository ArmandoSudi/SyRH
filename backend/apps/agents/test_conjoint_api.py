"""The wife's API. See specs/2026-11-27-wife (D9, D10)."""

from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.validations import services

from .models import CONJOINT_UNIQUE, EPOUX_EXCLU, Conjoint
from .test_access import member
from .test_conjoint_validation import Base


class ConjointApiTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # The attaché of the circuit enters dependants for this test.
        cls.attache.groups.add(Group.objects.get(name="Administration du personnel"))
        cls.chef_bureau.groups.add(Group.objects.get(name="Administration du personnel"))

    def api(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def url(self, agent=None):
        return f"/api/agents/{(agent or self.mari).pk}/conjoint/"

    DATA = {"nom": "Mbuyi", "postnom": "Kanku", "prenom": "Ruth", "date_naissance": "1990-01-01",
            "lieu_naissance": "Kananga", "date_mariage": "2015-06-06"}  # fmt: skip

    def test_add_opens_a_draft(self):
        response = self.api(self.attache).post(self.url(), self.DATA, format="json")
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["nom"], body["operation"]["statut"]), ("Mbuyi", "brouillon"))
        self.assertEqual(body["operation"]["auteur"], self.attache.pk)
        row = Conjoint.objects.get()
        self.assertEqual((row.cree_par, row.operation.type_operation), (self.attache, "mariage"))

    def test_who_may_add(self):
        for name in ("Gestion de carrière", "Rémunération", "Social", "Direction RH"):
            with self.subTest(name):
                user = member(f"u-{name}", name)
                self.assertEqual(self.api(user).post(self.url(), self.DATA, format="json")
                                 .status_code, 403)  # fmt: skip
        chef = member("chef-adm", "Chef de service — Administration du personnel")
        self.assertEqual(self.api(chef).post(self.url(), self.DATA, format="json").status_code, 201)

    def test_refusals_on_their_fields(self):
        femme = self.agent("Femme")
        femme.sexe = "F"
        femme.save()
        response = self.api(self.attache).post(self.url(femme), self.DATA, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["agent"], [EPOUX_EXCLU])
        self.api(self.attache).post(self.url(), self.DATA, format="json")
        second = self.api(self.attache).post(self.url(), self.DATA, format="json")
        self.assertEqual(second.json()["agent"], [CONJOINT_UNIQUE])
        futur = {**self.DATA, "date_mariage": "2099-01-01"}
        bad = self.api(self.attache).post(self.url(self.agent("Autre")), futur, format="json")
        self.assertIn("date_mariage", bad.json())
        self.assertIn("nom", self.api(self.attache).post(self.url(self.agent("X")), {},
                                                         format="json").json())  # fmt: skip

    def test_correct_a_draft_then_a_rejected_wife_not_a_submitted_one(self):
        body = self.api(self.attache).post(self.url(), self.DATA, format="json").json()
        detail = f"{self.url()}{body['id']}/"
        response = self.api(self.attache).patch(detail, {"prenom": "Ruthie"}, format="json")
        self.assertEqual(response.status_code, 200, response.json())
        row = Conjoint.objects.get()
        self.acte(row)
        operation = services.soumettre(row.operation, self.attache)
        refused = self.api(self.attache).patch(detail, {"prenom": "R"}, format="json")
        self.assertEqual(refused.status_code, 400)
        services.rejeter(operation, self.chef_bureau, "La date du mariage est fausse.")
        ok = self.api(self.attache).patch(detail, {"date_mariage": "2016-06-06"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.json())
        self.assertEqual(ok.json()["operation"]["statut"], "rejetee")
        self.assertEqual(services.soumettre(row.operation, self.attache).statut, "soumise")
        other = self.api(member("carriere", "Gestion de carrière")).patch(detail, {}, format="json")
        self.assertEqual(other.status_code, 403)

    def test_the_detail_carries_the_wife_for_every_reader(self):
        self.assertEqual(
            self.api(self.attache).get(f"/api/agents/{self.mari.pk}/").json()["conjoints"], []
        )
        self.api(self.attache).post(self.url(), self.DATA, format="json")
        for user in (self.attache, member("social", "Social")):
            body = self.api(user).get(f"/api/agents/{self.mari.pk}/").json()
            self.assertEqual(body["conjoints"][0]["nom"], "Mbuyi")
            self.assertEqual(body["conjoints"][0]["operation"]["statut"], "brouillon")
        events = self.api(self.attache).get(f"/api/agents/{self.mari.pk}/evenements/").json()
        mariage = next(e for e in events if e["modele"] == "conjoint")
        self.assertEqual((mariage["evenement"], mariage["details"]["nom"]), ("mariage", "Mbuyi"))
