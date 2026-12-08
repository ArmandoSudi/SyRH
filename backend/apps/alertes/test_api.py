"""The alerts API. See specs/2026-12-03-alert-engine (D17, D18)."""

from datetime import date, timedelta

from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agents.models import Enfant
from apps.agents.test_conjoint import agent
from apps.agents.test_enfant import enfant, limite_age
from apps.referentiels.models import TypeAlerte
from apps.referentiels.test_edition import member

from . import moteur, registre
from .acces import NON_DESTINATAIRE
from .models import Alerte, ExecutionAlertes

URL = "/api/alertes/"
TODAY = timezone.localdate()


def ne_pour(jours: int) -> date:
    """Born so as to reach 25 in `jours` days from today."""
    return date(TODAY.year - 25, TODAY.month, TODAY.day) + timedelta(days=jours)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        limite_age()
        cls.enfant_type = TypeAlerte.objects.get(code="ENFANT_LIMITE_AGE")
        cls.autre_type = TypeAlerte.objects.create(code="TEST", nom="Autre échéance",
                                                   delais_jours=[30])  # fmt: skip
        cls.autre_type.groupes.set([Group.objects.get(name="Rémunération")])
        cls.personnel = member("personnel", "Administration du personnel")
        cls.direction = member("direction", "Direction RH")
        cls.remuneration = member("remuneration", "Rémunération")
        cls.auditeur = member("auditeur", "Auditeur")
        cls.admin = member("admin", "Administrateur système")
        cls.parent = agent("A/1")
        cls.enfants = []
        for jours, prenom in ((60, "Grâce"), (20, "Paul")):
            row = enfant(cls.parent, prenom=prenom, date_naissance=ne_pour(jours))
            Enfant._base_manager.bulk_create([row])
            cls.enfants.append(row)
        cls.autre_agent = agent("A/2")
        with registre.temporaire("TEST", lambda c: [registre.Echeance(
                cls.autre_agent.pk, cls.autre_agent, TODAY + timedelta(days=5))]):  # fmt: skip
            moteur.calculer(TODAY)

    def get(self, user, url=URL, **params):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client.get(url, params)


class ListTests(Base):
    def test_a_recipient_reads_the_alerts_of_their_types_soonest_first(self):
        response = self.get(self.personnel)
        self.assertEqual(response.status_code, 200)
        rows = response.json()["results"]
        self.assertEqual([(r["objet_libelle"].split(",")[0], r["delai_jours"]) for r in rows], [
            ("Enfant : Paul Mbuyi Kanku", 90), ("Enfant : Paul Mbuyi Kanku", 30),
            ("Enfant : Grâce Mbuyi Kanku", 90),
        ])  # fmt: skip
        first = rows[0]
        self.assertEqual(first["jours_restants"], 20)
        self.assertEqual(first["agent"], {"id": self.parent.pk, "matricule": "A/1",
                                          "nom": "Agent"})  # fmt: skip
        self.assertEqual((first["type_code"], first["etat_libelle"]),
                         ("ENFANT_LIMITE_AGE", "Ouverte"))  # fmt: skip

    def test_each_reader_sees_only_their_types(self):
        rows = self.get(self.remuneration).json()["results"]
        self.assertEqual({r["type_code"] for r in rows}, {"TEST"})
        self.assertEqual(len(self.get(self.direction).json()["results"]), 3)

    def test_filter_by_type(self):
        self.remuneration.groups.add(Group.objects.get(name="Direction RH"))
        rows = self.get(self.remuneration, type=self.enfant_type.pk).json()["results"]
        self.assertEqual({r["type_code"] for r in rows}, {"ENFANT_LIMITE_AGE"})

    def test_closed_alerts_on_demand_within_90_days(self):
        Enfant._base_manager.filter(pk=self.enfants[0].pk).update(date_naissance=ne_pour(200))
        moteur.calculer(TODAY)  # Grâce's deadline left the horizon: resolved
        self.assertEqual(len(self.get(self.personnel).json()["results"]), 2)
        resolues = self.get(self.personnel, etat="resolue").json()["results"]
        self.assertEqual([r["etat"] for r in resolues], ["resolue"])
        self.assertEqual(len(self.get(self.personnel, etat="fermees").json()["results"]), 1)
        Alerte.objects.filter(etat="resolue").update(fermee_le=TODAY - timedelta(days=91))
        self.assertEqual(self.get(self.personnel, etat="resolue").json()["results"], [])

    def test_unknown_state_answers_in_french(self):
        response = self.get(self.personnel, etat="autre")
        self.assertEqual(response.status_code, 400)
        self.assertIn("État inconnu", response.json()["etat"][0])

    def test_access(self):
        self.assertEqual(self.get(None).status_code, 401)
        for user in (self.auditeur, self.admin):
            response = self.get(user)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["detail"], NON_DESTINATAIRE)

    def test_adding_a_group_gives_its_users_the_alerts(self):
        self.enfant_type.groupes.add(Group.objects.get(name="Auditeur"))
        self.assertEqual(self.get(self.auditeur).status_code, 200)

    def test_the_query_count_is_fixed(self):
        def count():
            with CaptureQueriesContext(connection) as context:
                self.get(self.direction)
            return len(context.captured_queries)

        before = count()
        for i in range(5):
            row = enfant(self.parent, prenom=f"E{i}", date_naissance=ne_pour(10 + i))
            Enfant._base_manager.bulk_create([row])
        moteur.calculer(TODAY)
        self.assertEqual(count(), before)


class TypesTests(Base):
    def test_the_types_a_user_receives(self):
        types = self.get(self.personnel, f"{URL}types/").json()
        self.assertEqual(
            [t["code"] for t in types],
            ["ENFANT_LIMITE_AGE", "FIN_STAGE", "LIMITE_MALADIE", "RETOUR_MATERNITE"],
        )


class ExecutionTests(Base):
    def test_the_last_run_without_its_error_for_recipients(self):
        failed = ExecutionAlertes.objects.create(jour=TODAY, etat="echouee", erreur="Trace",
                                                 fin=timezone.now())  # fmt: skip
        body = self.get(self.personnel, f"{URL}derniere-execution/").json()
        self.assertEqual((body["id"], body["etat"], body["etat_libelle"]),
                         (failed.pk, "echouee", "Échoué"))  # fmt: skip
        self.assertIsNone(body["erreur"])

    def test_administrators_read_the_error_without_receiving_alerts(self):
        ExecutionAlertes.objects.create(jour=TODAY, etat="echouee", erreur="Trace")
        response = self.get(self.admin, f"{URL}derniere-execution/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["erreur"], "Trace")
        self.assertEqual(self.get(self.admin).status_code, 403)  # the alerts themselves

    def test_who_reads_the_last_run(self):
        url = f"{URL}derniere-execution/"
        self.assertEqual(self.get(None, url).status_code, 401)
        self.assertEqual(self.get(self.auditeur, url).status_code, 200)  # Référentiels reader
        self.assertEqual(self.get(member("personne"), url).status_code, 403)

    def test_totals(self):
        body = self.get(self.personnel, f"{URL}derniere-execution/").json()
        self.assertEqual(body["totaux"], {"ouvertes": 4, "echues": 0, "resolues": 0})


class MeTests(Base):
    def test_me_says_whether_the_user_receives_alerts(self):
        me = "/api/auth/me/"
        self.assertTrue(self.get(self.personnel, me).json()["recoit_alertes"])
        self.assertFalse(self.get(self.auditeur, me).json()["recoit_alertes"])
