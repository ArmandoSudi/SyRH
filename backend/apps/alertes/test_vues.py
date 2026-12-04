"""Alerts seen per user. See specs/2026-12-04-notifications (D1 to D5; validation V1 to V3)."""

from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.agents.models import Enfant
from apps.agents.test_enfant import enfant

from . import moteur
from .models import Alerte, EtatAlerte, Vue
from .test_api import TODAY, URL, Base, ne_pour


class VueTests(Base):
    def post(self, user, url):
        client = APIClient()
        client.force_authenticate(user)
        return client.post(url)

    def enfant_alertes(self):
        return Alerte.objects.filter(type=self.enfant_type).order_by("pk")

    def test_alerts_are_new_until_seen(self):
        rows = self.get(self.personnel).json()["results"]
        self.assertTrue(all(row["nouvelle"] for row in rows))

    def test_seen_once_for_the_user_only(self):
        alerte = self.enfant_alertes().first()
        for _ in range(2):
            self.assertEqual(self.post(self.personnel, f"{URL}{alerte.pk}/vue/").status_code, 204)
        self.assertEqual(Vue.objects.filter(alerte=alerte).count(), 1)
        mine = {r["id"]: r["nouvelle"] for r in self.get(self.personnel).json()["results"]}
        theirs = {r["id"]: r["nouvelle"] for r in self.get(self.direction).json()["results"]}
        self.assertFalse(mine[alerte.pk])
        self.assertTrue(theirs[alerte.pk])

    def test_an_alert_of_a_type_not_received_answers_404(self):
        autre = Alerte.objects.get(type=self.autre_type)
        self.assertEqual(self.post(self.personnel, f"{URL}{autre.pk}/vue/").status_code, 404)
        self.assertEqual(self.post(self.personnel, f"{URL}999999/vue/").status_code, 404)
        self.assertFalse(Vue.objects.exists())

    def test_a_closed_alert_can_be_marked(self):
        alerte = self.enfant_alertes().first()
        Alerte.objects.filter(pk=alerte.pk).update(etat=EtatAlerte.ECHUE, fermee_le=TODAY)
        self.assertEqual(self.post(self.personnel, f"{URL}{alerte.pk}/vue/").status_code, 204)

    def test_anonymous_and_non_recipients_are_refused(self):
        alerte = self.enfant_alertes().first()
        self.assertEqual(APIClient().post(f"{URL}{alerte.pk}/vue/").status_code, 401)
        self.assertEqual(self.post(self.auditeur, f"{URL}{alerte.pk}/vue/").status_code, 403)
        self.assertEqual(self.get(self.auditeur, f"{URL}compte/").status_code, 403)

    def test_mark_all_then_the_count_is_zero(self):
        self.assertEqual(self.get(self.personnel, f"{URL}compte/").json(), {"nouvelles": 3})
        self.assertEqual(self.post(self.personnel, f"{URL}tout-vu/").status_code, 204)
        self.assertEqual(self.get(self.personnel, f"{URL}compte/").json(), {"nouvelles": 0})
        self.assertEqual(Vue.objects.filter(utilisateur=self.personnel).count(), 3)
        self.assertEqual(self.post(self.personnel, f"{URL}tout-vu/").status_code, 204)
        self.assertEqual(Vue.objects.filter(utilisateur=self.personnel).count(), 3)
        self.assertEqual(self.get(self.direction, f"{URL}compte/").json(), {"nouvelles": 3})

    def test_the_count_leaves_out_closed_alerts(self):
        alerte = self.enfant_alertes().first()
        Alerte.objects.filter(pk=alerte.pk).update(etat=EtatAlerte.RESOLUE, fermee_le=TODAY)
        self.assertEqual(self.get(self.personnel, f"{URL}compte/").json(), {"nouvelles": 2})

    def test_recent_lists_open_alerts_unseen_first(self):
        alertes = list(self.enfant_alertes())
        self.post(self.personnel, f"{URL}{alertes[0].pk}/vue/")
        rows = self.get(self.personnel, f"{URL}recentes/").json()
        self.assertEqual(len(rows), 3)
        self.assertEqual([r["nouvelle"] for r in rows], [True, True, False])
        self.assertEqual(rows[-1]["id"], alertes[0].pk)

    def test_recent_lists_at_most_ten(self):
        for i in range(12):
            Enfant._base_manager.bulk_create(
                [enfant(self.parent, prenom=f"E{i}", date_naissance=ne_pour(10 + i))]
            )
        moteur.calculer(TODAY)
        self.assertEqual(len(self.get(self.personnel, f"{URL}recentes/").json()), 10)

    def count_queries(self, url) -> int:
        client = APIClient()
        client.force_authenticate(self.personnel)
        with CaptureQueriesContext(connection) as context:
            client.get(url)
        return len(context.captured_queries)

    def test_list_count_and_recent_run_in_a_fixed_number_of_queries(self):
        before = [self.count_queries(u) for u in (URL, f"{URL}compte/", f"{URL}recentes/")]
        for i in range(8):
            Enfant._base_manager.bulk_create(
                [enfant(self.parent, prenom=f"F{i}", date_naissance=ne_pour(5 + i))]
            )
        moteur.calculer(TODAY + timedelta(days=0))
        self.post(self.personnel, f"{URL}{self.enfant_alertes().first().pk}/vue/")
        after = [self.count_queries(u) for u in (URL, f"{URL}compte/", f"{URL}recentes/")]
        self.assertEqual(before, after)
