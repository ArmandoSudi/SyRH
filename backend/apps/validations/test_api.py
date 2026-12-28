"""The Validations API. See specs/2026-11-26-validation-workflow (D9, D18, D19)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit

from . import services
from .models import RegleApprobation, TypeOperation
from .testing import Hierarchie

URL = "/api/validations/"


class Base(Hierarchie):
    def api(self, user):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def ids(self, user, boite):
        response = self.api(user).get(f"{URL}?boite={boite}")
        self.assertEqual(response.status_code, 200, response.content)
        return [row["id"] for row in response.json()]


class InboxTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.brouillon = cls.operation(cls.attache)
        cls.soumise = services.soumettre(cls.operation(cls.attache), cls.attache)
        cls.du_chef = services.soumettre(cls.operation(cls.chef_bureau), cls.chef_bureau)
        engagement = cls.operation(cls.attache_baut, TypeOperation.ENGAGEMENT)
        engagement = services.soumettre(engagement, cls.attache_baut)
        cls.a_approuver = services.valider(engagement, cls.chef_service)

    def test_a_valider_holds_what_the_user_may_decide_now(self):
        self.assertEqual(self.ids(self.chef_bureau, "a_valider"), [self.soumise.pk])
        self.assertEqual(self.ids(self.chef_service, "a_valider"), [self.du_chef.pk])
        self.assertEqual(self.ids(self.directeur, "a_valider"), [self.a_approuver.pk])
        self.assertEqual(self.ids(self.attache, "a_valider"), [])

    def test_mes_saisies_holds_the_users_own(self):
        self.assertEqual(
            set(self.ids(self.attache, "mes_saisies")), {self.brouillon.pk, self.soumise.pk}
        )

    def test_suivi_for_the_direction_rh_only(self):
        self.assertEqual(
            set(self.ids(self.directeur, "suivi")),
            {self.soumise.pk, self.du_chef.pk, self.a_approuver.pk},
        )
        response = self.api(self.chef_service).get(f"{URL}?boite=suivi")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.api(self.attache).get(f"{URL}?boite=x").status_code, 400)

    def test_row_fields(self):
        row = self.api(self.directeur).get(f"{URL}?boite=suivi").json()
        row = next(r for r in row if r["id"] == self.a_approuver.pk)
        self.assertEqual(row["etape"], "approbation")
        self.assertEqual(row["unite"]["code"], "BAUT")
        self.assertEqual(row["jours_attente"], 0)
        self.assertEqual(row["type_libelle"], "Engagement")
        self.assertEqual(row["statut_libelle"], "À approuver")
        self.assertTrue(row["peut_decider"])
        self.assertFalse(row["peut_soumettre"])
        self.assertEqual(row["problemes"], [])

    def test_counter(self):
        for user, count in ((self.chef_bureau, 1), (self.directeur, 1), (self.attache, 0)):
            with self.subTest(user.username):
                body = self.api(user).get(f"{URL}compteur/").json()
                self.assertEqual(body, {"a_valider": count})

    def test_access(self):
        self.assertEqual(self.api(None).get(URL).status_code, 401)
        nobody = get_user_model().objects.create_user("x")
        self.assertEqual(self.api(nobody).get(URL).status_code, 403)
        detail = self.api(self.chef_service).get(f"{URL}{self.soumise.pk}/").json()
        self.assertEqual([d["etape"] for d in detail["decisions"]], ["soumission"])


class ActionTests(Base):
    def post(self, user, operation, verb, data=None):
        return self.api(user).post(f"{URL}{operation.pk}/{verb}/", data or {}, format="json")

    def test_submit_validate(self):
        operation = self.operation(self.attache)
        response = self.post(self.attache, operation, "soumettre")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["statut"], "soumise")
        self.assertEqual(self.post(self.chef_bureau, operation, "valider").json()["statut"],
                         "validee")  # fmt: skip

    def test_refusals(self):
        operation = self.operation(self.attache)
        self.assertEqual(self.post(self.chef_bureau, operation, "soumettre").status_code, 403)
        self.assertEqual(self.post(self.chef_bureau, operation, "valider").status_code, 400)
        self.post(self.attache, operation, "soumettre")
        self.assertEqual(self.post(self.attache, operation, "valider").status_code, 403)
        self.assertEqual(self.post(self.chef_service, operation, "valider").status_code, 403)
        response = self.post(self.chef_bureau, operation, "rejeter", {"motif": "court"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("motif", response.json())
        self.assertEqual(self.post(self.chef_bureau, operation, "rejeter").status_code, 400)

    def test_reject_then_resubmit(self):
        operation = services.soumettre(self.operation(self.attache), self.attache)
        response = self.post(self.chef_bureau, operation, "rejeter",
                             {"motif": "La date d'effet est erronée."})  # fmt: skip
        body = response.json()
        self.assertEqual((body["statut"], body["dernier_motif"]),
                         ("rejetee", "La date d'effet est erronée."))  # fmt: skip
        self.assertTrue(body["peut_soumettre"] is False)  # the chef is not the author
        mine = self.api(self.attache).get(f"{URL}?boite=mes_saisies").json()[0]
        self.assertTrue(mine["peut_soumettre"])
        self.assertEqual(self.post(self.attache, operation, "soumettre").status_code, 200)


class RuleTests(Base):
    URL = f"{URL}regles/"

    def test_read_by_everyone_with_agents(self):
        rows = self.api(self.attache).get(self.URL).json()
        self.assertEqual(len(rows), 35)
        self.assertEqual(
            {r["type_operation"] for r in rows if r["approbation_direction_rh"]},
            {
                "engagement",
                "promotion",
                "sortie",
                "sanction",
                "cloture_paie",
                "bascule_paie",
                "exclusion_soins",
                "plan_formation",
            },
        )

    def test_changed_by_the_direction_rh_only(self):
        regle = RegleApprobation.objects.get(type_operation="mutation")
        url = f"{self.URL}{regle.pk}/"
        self.assertEqual(
            self.api(self.chef_service).patch(url, {"approbation_direction_rh": True},
                                              format="json").status_code,
            403,
        )  # fmt: skip
        response = self.api(self.directeur).patch(url, {"approbation_direction_rh": True},
                                                  format="json")  # fmt: skip
        self.assertEqual(response.status_code, 200, response.json())
        regle.refresh_from_db()
        self.assertTrue(regle.approbation_direction_rh)
        entry = EntreeAudit.objects.filter(table__model="regleapprobation").order_by("pk").last()
        self.assertEqual(entry.auteur, self.directeur)
        self.assertEqual(self.api(self.directeur).delete(url).status_code, 405)

    def test_direction_rh_group_holds_the_permissions(self):
        group = Group.objects.get(name="Direction RH")
        names = set(group.permissions.values_list("codename", flat=True))
        self.assertTrue({"suivre_operations", "change_regleapprobation"} <= names)


class EventTests(Base):
    def test_events_and_detail_carry_their_operation(self):
        from datetime import date

        from apps.agents.models import Affectation
        from apps.agents.validation import ouvrir_operation

        agent = self.attache.agent
        row = Affectation.objects.create(agent=agent, unite=self.baut, fonction=self.f_atb,
                                         date_effet=date(2026, 2, 1))  # fmt: skip
        operation = ouvrir_operation(row, self.attache)
        operation = services.rejeter(services.soumettre(operation, self.attache),
                                     self.chef_bureau, "Mauvaise unité choisie.")  # fmt: skip
        events = self.api(self.attache).get(f"/api/agents/{agent.pk}/evenements/").json()
        mutation = next(e for e in events if e["id"] == row.pk)
        self.assertEqual(mutation["operation"]["statut"], "rejetee")
        self.assertEqual(mutation["operation"]["dernier_motif"], "Mauvaise unité choisie.")
        self.assertEqual(mutation["operation"]["auteur"], self.attache.pk)
        legacy = next(e for e in events if e["id"] != row.pk)
        self.assertIsNone(legacy["operation"])

    def test_me_returns_the_agent(self):
        body = self.api(self.attache).get("/api/auth/me/").json()
        self.assertEqual(body["agent"]["id"], self.attache.agent_id)
