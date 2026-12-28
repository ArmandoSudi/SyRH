"""Monthly attendance report. See specs/2026-12-08-attendance-report (validation A1 to A4)."""

import importlib
from datetime import date
from io import BytesIO

from django.apps import apps as django_apps
from django.contrib.auth.models import Group
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from openpyxl import load_workbook

from apps.audit.models import EntreeAudit
from apps.referentiels.models import JourFerie, TypeAbsence, TypeContrat
from apps.validations.models import Operation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import absences
from .jours_paie import fin_du_mois, mois_suivant
from .models import Affectation, Contrat
from .presence_views import MOIS_FUTUR, REFUS
from .presences import SANS_SERVICE, Jours, presences
from .test_access import member
from .test_jours_paie import Base as JoursBase

URL = "/api/agents/presences/"
MARS = date(2025, 3, 1)  # 21 expected days
LECTEURS = ("Administration du personnel", "Chef de service — Administration du personnel",
            "Direction RH", "Auditeur")  # fmt: skip


class Base(JoursBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        TypeAbsence.objects.filter(pk__in=[cls.injustifiee.pk, cls.maladie.pk]).update_audited(
            None, compte_absenteisme=True
        )

    def ligne(self, mois=MARS, agent=None, unite=None) -> dict | None:
        agent = agent or self.lui
        rows = presences(mois, unite)["agents"]
        return next((li for li in rows if li["agent"] == agent.pk), None)

    def chiffres(self, *args, **kwargs) -> tuple:
        li = self.ligne(*args, **kwargs)
        return li["attendus"], li["presents"], sum(li["absents"].values())

    def service(self, data, unite) -> dict | None:
        cle = unite and unite.pk
        return next((s for s in data["services"] if s["unite"] == cle), None)


class JoursTests(Base):
    """A1."""

    def test_weekends_and_holidays_left_out(self):
        self.assertEqual(self.chiffres(), (21, 21, 0))
        self.injustifier(date(2025, 3, 6), date(2025, 3, 11))  # Thursday to Tuesday
        self.assertEqual(self.chiffres(), (21, 17, 4))
        JourFerie.objects.create(nom="Deuil", jour=10, mois=3, annee=2025, date_ouverture=D2015)
        self.assertEqual(self.chiffres(), (20, 17, 3))

    def test_only_validated_absences_to_their_actual_end(self):
        for jour, statut in ((3, S.BROUILLON), (4, S.SOUMISE), (5, S.A_APPROUVER), (6, S.REJETEE)):
            self.injustifier(date(2025, 3, jour), statut=statut)
        data = presences(MARS)
        self.assertEqual((self.chiffres(), data["en_attente"]), ((21, 21, 0), 3))
        self.assertEqual(presences(MARS, self.baut)["en_attente"], 0)
        row = self.injustifier(date(2025, 3, 27), date(2025, 4, 4))
        self.assertEqual(self.chiffres(), (21, 18, 3))
        self.assertEqual(self.chiffres(date(2025, 4, 1))[2], 4)
        absences.raccourcir(row, date(2025, 3, 28), self.personnel)
        self.assertEqual((self.chiffres()[2], self.chiffres(date(2025, 4, 1))[2]), (2, 0))
        absences.annuler(row, "Erreur de saisie", self.personnel)
        self.assertEqual(self.chiffres(), (21, 21, 0))

    def test_paid_and_unvalidated_types_are_absences_too(self):
        self.absenter(self.conge, date(2025, 3, 10), date(2025, 3, 14), agent=self.lui)
        self.absenter(self.libre, date(2025, 3, 17), date(2025, 3, 17), agent=self.lui, statut=None)
        li = self.ligne()
        self.assertEqual(li["absents"], {self.conge.pk: 5, self.libre.pk: 1})
        self.assertEqual((li["presents"], li["taux"]), (15, 0.0))

    def test_hired_and_gone_during_the_month(self):
        agent = self.agent("Nouveau")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=date(2025, 3, 24))
        self.assertEqual(self.chiffres(agent=agent), (6, 6, 0))
        self.assertIsNone(self.ligne(date(2025, 2, 1), agent=agent))
        cdd = TypeContrat.objects.create(code="TCDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        Contrat.objects.create(agent=(court := self.agent("Court")), type_contrat=cdd,
                               date_debut=MARS, date_fin=date(2025, 3, 14))  # fmt: skip
        self.assertEqual(self.chiffres(agent=court), (10, 10, 0))
        self.sortir(date(2025, 3, 5), agent=self.elle)
        self.assertEqual(self.chiffres(agent=self.elle), (3, 3, 0))
        self.assertIsNone(self.ligne(date(2025, 4, 1), agent=self.elle))

    def test_suspended_until_the_actual_return(self):
        row = self.saisir(date(2025, 3, 10), date(2025, 3, 14), agent=self.lui)
        self.assertEqual(self.chiffres(), (5, 5, 0))  # no return recorded
        self.reprendre(row, date(2025, 3, 24), S.SOUMISE)
        self.assertEqual(self.chiffres(), (5, 5, 0))
        Operation.objects.filter(reprises__suspension=row).update_audited(None, statut=S.VALIDEE)
        self.assertEqual(self.chiffres(), (11, 11, 0))

    def test_the_current_month_stops_today_and_a_future_one_is_refused(self):
        today = timezone.localdate()
        data = self.api(self.personnel).get(URL).json()
        self.assertEqual((data["mois"], data["fin"]), (f"{today:%Y-%m}", today.isoformat()))
        self.assertEqual(data["complet"], today == fin_du_mois(today))
        jours = (today.replace(day=n) for n in range(1, today.day + 1))
        feries = JourFerie.objects.dates(today.replace(day=1), today)
        attendus = sum(1 for j in jours if j.weekday() < 5 and j not in feries)
        li = self.ligne(today.replace(day=1))
        self.assertEqual(li["attendus"] if li else 0, attendus)
        futur = mois_suivant(today.replace(day=1))
        response = self.api(self.personnel).get(URL, {"mois": f"{futur:%Y-%m}"})
        self.assertEqual((response.status_code, response.json()), (400, {"mois": [MOIS_FUTUR]}))


class ServicesTests(Base):
    """A2."""

    def test_a_transfer_splits_the_days(self):
        self.injustifier(date(2025, 3, 13), date(2025, 3, 18))  # 2 days in each unit
        Affectation.objects.create(agent=self.lui, unite=self.baut, fonction=self.f_jur,
                                   date_effet=date(2025, 3, 17))  # fmt: skip
        self.assertEqual(self.chiffres(unite=self.bcar), (10, 8, 2))
        self.assertEqual(self.chiffres(unite=self.baut), (11, 9, 2))
        self.assertEqual(self.chiffres(), (21, 17, 4))
        self.assertEqual(self.ligne()["unite_nom"], self.baut.nom)
        self.assertEqual(self.ligne(unite=self.bcar)["unite_nom"], self.bcar.nom)

    def test_units_include_those_below_and_add_up_to_the_total(self):
        agent = self.agent("Sans poste")
        Contrat.objects.create(agent=agent, type_contrat=self.cdi, date_debut=D2015)
        data = presences(MARS)
        bcar, baut = self.service(data, self.bcar), self.service(data, self.baut)
        scar = self.service(data, self.scar)
        chefs = scar["agents"] - bcar["agents"] - baut["agents"]
        self.assertEqual(scar["attendus"], bcar["attendus"] + baut["attendus"] + 21 * chefs)
        self.assertGreater(chefs, 0)
        self.assertEqual((scar["niveau"], bcar["niveau"]), (1, 2))
        sans = self.service(data, None)
        self.assertEqual((sans["nom"], sans["attendus"]), (SANS_SERVICE, 21))
        racines = [s["attendus"] for s in data["services"] if s["niveau"] == 0]
        self.assertEqual(sum(racines), data["total"]["attendus"])
        self.assertEqual(sum(li["attendus"] for li in data["agents"]), data["total"]["attendus"])
        partiel = presences(MARS, self.scar)
        self.assertEqual(partiel["services"][0], {**scar, "niveau": 0})
        self.assertIsNone(self.service(partiel, None))
        self.assertIsNone(self.service(partiel, self.drh))
        self.assertEqual(partiel["total"]["attendus"], scar["attendus"])

    def test_the_rate_reads_the_types_that_count_past_months_included(self):
        self.injustifier(date(2025, 3, 3), date(2025, 3, 4))
        self.absenter(self.conge, date(2025, 3, 10), date(2025, 3, 10), agent=self.lui)
        self.assertEqual(self.ligne()["taux"], 9.5)  # 2 of 21
        self.assertEqual([(t["nom"], t["compte"]) for t in presences(MARS)["types"]],
                         [("Absence injustifiée", True), ("Congé annuel", False)])  # fmt: skip
        self.conge.compte_absenteisme = True
        self.conge.save()  # in use: still editable
        self.assertEqual(self.ligne()["taux"], 14.3)
        self.assertIsNone(Jours().as_dict(set())["taux"])

    def test_the_types_that_count_at_first(self):
        TypeAbsence.objects.update_audited(None, compte_absenteisme=False)
        migration = importlib.import_module("apps.referentiels.migrations.0039_absenteisme")
        migration.cocher(django_apps, None)
        comptes = TypeAbsence.objects.filter(compte_absenteisme=True)
        self.assertEqual(set(comptes.values_list("code", flat=True)), {"AUT", "INJ", "MAL", "TMAL"})

    def test_as_many_queries_whatever_the_agents(self):
        def requetes():
            with CaptureQueriesContext(connection) as ctx:
                presences(MARS)
            return len(ctx)

        self.injustifier(date(2025, 3, 3))
        avant = requetes()
        for n in range(5):
            agent = self.personne(f"plus{n}", self.baut, self.f_atb, user=False)
            self.absenter(self.injustifiee, date(2025, 3, 3), date(2025, 3, 4), agent=agent)
        self.assertEqual(requetes(), avant)


class AccesTests(Base):
    """A3."""

    def test_readers_of_presences_only(self):
        for groupe in Group.objects.all():
            user = member(f"u{groupe.pk}", groupe.name)
            attendu = 200 if groupe.name in LECTEURS else 403
            for url in (URL, f"{URL}export/"):
                with self.subTest(groupe=groupe.name, url=url):
                    response = self.api(user).get(url)
                    self.assertEqual(response.status_code, attendu)
                    if attendu == 403:
                        self.assertEqual(response.json()["detail"], REFUS)

    def test_no_reason_in_the_answer(self):
        row = self.injustifier(date(2025, 3, 3))
        self.assertEqual(row.motif, "Repos")
        self.assertNotContains(self.api(self.personnel).get(URL, {"mois": "2025-03"}), "Repos")

    def test_only_reference_editors_change_the_setting_audited(self):
        url = f"/api/referentiels/types-absence/{self.conge.pk}/"
        body = {"compte_absenteisme": True}
        refuse = self.api(self.personnel).patch(url, body, format="json")
        self.assertEqual(refuse.status_code, 403)
        response = self.api(self.attache).patch(url, body, format="json")  # Gestion de carrière
        self.assertEqual((response.status_code, response.json()["compte_absenteisme"]), (200, True))
        entree = EntreeAudit.objects.filter(
            table__model="typeabsence", objet_id=self.conge.pk, action="modification"
        ).latest("pk")
        self.assertEqual(entree.auteur, self.attache)


class ExportTests(Base):
    """A4."""

    def test_the_figures_of_the_page(self):
        self.injustifier(date(2025, 3, 3), date(2025, 3, 4))
        self.absenter(self.conge, date(2025, 3, 10), date(2025, 3, 10), agent=self.elle)
        for params in ({}, {"unite": self.bcar.pk}):
            with self.subTest(params=params):
                params = {"mois": "2025-03", **params}
                data = self.api(self.personnel).get(URL, params).json()
                response = self.api(self.personnel).get(f"{URL}export/", params)
                self.assertIn("etat-de-presence-2025-03.xlsx", response["Content-Disposition"])
                wb = load_workbook(BytesIO(response.content))
                self.assertEqual(wb.sheetnames, ["Par agent", "Par service"])
                self.assertIn(data["unite_nom"] or "toute l'ARPTC", wb["Par agent"]["A1"].value)
                entetes = [c.value for c in wb["Par agent"][3]][5:8]
                self.assertEqual(entetes, ["En formation", "Absence injustifiée *", "Congé annuel"])
                ids = [str(t["id"]) for t in data["types"]]
                for feuille, cle in (("Par agent", "agents"), ("Par service", "services")):
                    rows = [r[3:] for r in wb[feuille].iter_rows(min_row=4, values_only=True)]
                    self.assertEqual(rows, [
                        (li["attendus"], li["presents"], li["formation"],
                         *(li["absents"].get(i, 0) for i in ids),
                         li["taux"])
                        for li in [*data[cle], data["total"]]
                    ])  # fmt: skip
