"""The retirement forecast through the API and its Excel export. See
specs/2026-12-03-retirement-forecast (D7 to D15)."""

from datetime import date, timedelta
from io import BytesIO

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.referentiels.models import Cle, Parametre
from apps.validations.testing import D2015

from .durees import ajoute_mois
from .models import Affectation, Agent, Contrat
from .test_access import member
from .test_sortie_agent import Base as SortieBase

URL = "/api/agents/retraites/"


def ne_pour(mois: int, age: int = 65) -> date:
    """A birth date whose `age`-th birthday is `mois` months from today."""
    return ajoute_mois(timezone.localdate(), mois - 12 * age)


class Base(SortieBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.today = timezone.localdate()
        Parametre.objects.create(cle=Cle.AGE_RETRAITE, valeur=65, date_ouverture=D2015)
        Parametre.objects.create(cle=Cle.DUREE_CARRIERE, valeur=30, date_ouverture=D2015)
        # The hierarchy's agents (born 1985, hired 2015) retire after 2040: off any horizon.
        cls.bientot = cls.ne("Bientot", ne_pour(2), cls.bcar)
        cls.annee2 = cls.ne("Deuxieme", ne_pour(14), cls.baut)
        cls.retard = cls.ne("Retard", ne_pour(-1), cls.baut)

    @classmethod
    def ne(cls, nom, naissance, unite):
        agent = cls.agent(nom)
        agent.date_naissance = naissance
        agent.save()
        Contrat.objects.create(agent=agent, type_contrat=cls.cdi, date_debut=D2015)
        Affectation.objects.create(agent=agent, unite=unite, fonction=cls.f_atb, date_effet=D2015)
        return agent

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def get(self, url=URL, user=None, **params):
        return self.api(user or self.attache).get(url, params)


def ids(rows):
    return [row["id"] for row in rows]


class ForecastTests(Base):
    def test_overdue_first_then_years(self):
        body = self.get().json()
        self.assertEqual((body["horizon"], body["seuils"]), (5, {"age": 65, "carriere": 30}))
        self.assertEqual(ids(body["en_retard"]), [self.retard.pk])
        self.assertEqual(body["en_retard"][0]["retraite"]["marque"], "retard")
        years = {g["annee"]: ids(g["agents"]) for g in body["annees"]}
        self.assertEqual(list(years), list(range(self.today.year, self.today.year + 5)))
        bientot = ajoute_mois(self.today, 2) - timedelta(days=1)
        self.assertIn(self.bientot.pk, years[bientot.year])
        annee2 = ajoute_mois(self.today, 14) - timedelta(days=1)
        self.assertIn(self.annee2.pk, years[annee2.year])
        self.assertEqual(sum(len(v) for v in years.values()), 2)

    def test_a_row(self):
        body = self.get().json()
        row = next(r for g in body["annees"] for r in g["agents"] if r["id"] == self.bientot.pk)
        self.assertEqual((row["unite"], row["fonction"], row["date_engagement"]),
                         ("Unité BCAR", "Fonction ATB", "2015-01-01"))  # fmt: skip
        r = row["retraite"]
        self.assertEqual((r["motif"], r["motif_nom"], r["marque"]),
                         ("age", "Limite d'âge", "3"))  # fmt: skip

    def test_exited_agents_are_left_out(self):
        self.sortir(self.today - timedelta(days=1), agent=self.retard, motif=self.retraite)
        self.assertEqual(self.get().json()["en_retard"], [])

    def test_horizon_bounds(self):
        for horizon in (0, 16, "x"):
            with self.subTest(horizon):
                response = self.get(horizon=horizon)
                self.assertEqual(response.status_code, 400)
                self.assertIn("horizon", response.json())
        self.assertEqual(len(self.get(horizon=15).json()["annees"]), 15)
        one = self.get(horizon=1).json()
        self.assertEqual([g["annee"] for g in one["annees"]], [self.today.year])

    def test_filters(self):
        par_unite = self.get(unite=self.scar.pk).json()  # BCAR and BAUT are below SCAR
        self.assertEqual(ids(par_unite["en_retard"]), [self.retard.pk])
        bcar = self.get(unite=self.bcar.pk).json()
        self.assertEqual(bcar["en_retard"], [])
        self.assertEqual([i for g in bcar["annees"] for i in ids(g["agents"])], [self.bientot.pk])
        carriere = self.get(motif="carriere").json()
        self.assertEqual(carriere["en_retard"], [])
        self.assertEqual(self.get(motif="autre").status_code, 400)

    def test_queries_do_not_grow_with_the_agents(self):
        def count():
            self.get()  # permissions cached on the first request
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.get().status_code, 200)
            return len(ctx.captured_queries)

        before = count()
        self.ne("Autre", ne_pour(5), self.baut)
        self.ne("Encore", ne_pour(30), self.bcar)
        self.assertEqual(count(), before)


class MissingParameterTests(SortieBase):
    def test_in_french(self):
        client = APIClient()
        client.force_authenticate(self.attache)
        response = client.get(URL)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Âge de la retraite", response.json()["detail"])


class ExportTests(Base):
    def test_same_rows_and_header(self):
        body = self.get(horizon=3).json()
        response = self.get(f"{URL}export/", horizon=3)
        self.assertEqual(response.status_code, 200)
        self.assertIn("previsions-retraite-", response["Content-Disposition"])
        ws = load_workbook(BytesIO(response.content)).active
        self.assertIn("âge de la retraite 65 ans, durée de carrière 30 ans", ws["A1"].value)
        self.assertEqual(ws["A3"].value, "Année")
        rows = list(ws.iter_rows(min_row=4, values_only=True))
        expected = [("En retard", r["matricule"]) for r in body["en_retard"]]
        expected += [(g["annee"], r["matricule"]) for g in body["annees"] for r in g["agents"]]
        self.assertEqual([(row[0], row[1]) for row in rows], expected)
        retard = rows[0]
        self.assertEqual((retard[8], retard[9]), ("Limite d'âge", "En retard"))
        self.assertEqual(retard[7].date(), ajoute_mois(self.today, -1) - timedelta(days=1))


class DetailTests(Base):
    def test_the_fiche_shows_the_forecast_none_after_an_exit(self):
        url = f"/api/agents/{self.bientot.pk}/"
        r = self.get(url).json()["retraite_prevue"]
        self.assertEqual((r["motif"], r["marque"]), ("age", "3"))
        self.sortir(self.today - timedelta(days=1), agent=self.bientot, motif=self.retraite)
        self.assertIsNone(self.get(url).json()["retraite_prevue"])
        self.assertIsNotNone(Agent.objects.get(pk=self.bientot.pk))


class AccessTests(Base):
    def test_every_agent_reader(self):
        for name in ("Gestion de carrière", "Administration du personnel", "Rémunération",
                     "Social", "Formation", "Direction RH", "Auditeur"):  # fmt: skip
            with self.subTest(name):
                user = member(f"r-{name}", name)
                self.assertEqual(self.get(user=user).status_code, 200)
                self.assertEqual(self.get(f"{URL}export/", user=user).status_code, 200)

    def test_others_refused(self):
        admin = member("admin-sys", "Administrateur système")
        self.assertEqual(self.get(user=admin).status_code, 403)
        self.assertEqual(self.api().get(URL).status_code, 401)
