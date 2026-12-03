"""Alert types. See specs/2026-12-03-alert-engine (D5, D19)."""

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

from apps.audit.models import EntreeAudit

from .models import DELAIS_REQUIS, DELAIS_TROP, TypeAlerte
from .test_edition import EditionTestCase

URL = "/api/referentiels/types-alerte/"


class Base(EditionTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.type = TypeAlerte.objects.create(code="TEST", nom="Échéance de test",
                                             delais_jours=[30, 90])  # fmt: skip
        cls.personnel = Group.objects.get_or_create(name="Administration du personnel")[0]

    def patch(self, user, data, pk=None):
        return self.client_for(user).patch(f"{URL}{pk or self.type.pk}/", data, format="json")


class RulesTests(Base):
    def test_lead_times_are_kept_largest_first(self):
        self.assertEqual(self.type.delais_jours, [90, 30])
        self.assertEqual(self.type.horizon, 90)

    def test_refuses_no_lead_time(self):
        self.type.delais_jours = []
        with self.assertRaises(ValidationError) as caught:
            self.type.full_clean()
        self.assertIn(DELAIS_REQUIS, caught.exception.message_dict["delais_jours"])

    def test_refuses_out_of_range_lead_times(self):
        for jours in (0, 731):
            self.type.delais_jours = [jours]
            with self.assertRaises(ValidationError) as caught:
                self.type.full_clean()
            self.assertEqual(caught.exception.message_dict["delais_jours"],
                             ["Chaque délai est un nombre de jours de 1 à 730."])  # fmt: skip

    def test_refuses_a_repeated_lead_time(self):
        self.type.delais_jours = [30, 90, 30]
        with self.assertRaises(ValidationError) as caught:
            self.type.save()
        self.assertEqual(caught.exception.message_dict["delais_jours"],
                         ["Un délai figure deux fois : 30 jours."])  # fmt: skip

    def test_refuses_more_than_ten_lead_times(self):
        self.type.delais_jours = list(range(1, 12))
        with self.assertRaises(ValidationError) as caught:
            self.type.full_clean()
        self.assertIn(DELAIS_TROP, caught.exception.messages)


class ApiTests(Base):
    def test_readers_list_the_types(self):
        response = self.client_for(self.auditeur).get(URL)
        self.assertEqual(response.status_code, 200)
        rows = {row["code"]: row for row in response.json()}
        self.assertEqual(rows["TEST"]["delais_jours"], [90, 30])

    def test_editor_corrects_lead_times_and_groups_audited(self):
        response = self.patch(self.carriere, {"delais_jours": [60, 120], "actif": False,
                                              "groupes": [self.personnel.pk]})  # fmt: skip
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["delais_jours"], [120, 60])
        self.assertEqual(body["groupes_noms"], ["Administration du personnel"])
        self.assertEqual(body["modifie_par"], self.carriere.pk)
        entries = EntreeAudit.objects.filter(table__model="typealerte",
                                               objet_id=self.type.pk)  # fmt: skip
        fields = {c["champ"] for e in entries for c in e.changements}
        self.assertTrue({"delais_jours", "actif", "groupes"} <= fields, fields)

    def test_the_code_never_changes(self):
        response = self.patch(self.carriere, {"code": "AUTRE"})
        self.assertEqual(response.status_code, 200)
        self.type.refresh_from_db()
        self.assertEqual(self.type.code, "TEST")

    def test_rules_answer_in_french(self):
        response = self.patch(self.admin, {"delais_jours": []})
        self.assertEqual(response.status_code, 400)
        self.assertIn(DELAIS_REQUIS, response.json()["delais_jours"])

    def test_no_creation_through_the_api(self):
        before = TypeAlerte.objects.count()
        response = self.client_for(self.carriere).post(
            URL, {"code": "X", "nom": "X", "delais_jours": [1]}, format="json"
        )
        self.assertIn(response.status_code, (403, 405))  # nobody holds add_typealerte
        self.assertEqual(TypeAlerte.objects.count(), before)

    def test_the_profiles_for_the_picker(self):
        response = self.client_for(self.auditeur).get(f"{URL}groupes/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Administration du personnel", [g["name"] for g in response.json()])

    def test_access(self):
        self.assertEqual(self.client_for(None).get(URL).status_code, 401)
        self.assertEqual(self.client_for(self.nobody).get(URL).status_code, 403)
        self.assertEqual(self.patch(self.remuneration, {"actif": False}).status_code, 403)
        self.assertEqual(self.patch(self.auditeur, {"actif": False}).status_code, 403)
        self.assertEqual(self.patch(self.admin, {"actif": False}).status_code, 200)
