"""The « Saisie du mois » grid. See specs/2026-12-07-absence-days-pay (validation A3, A4)."""

from datetime import date
from unittest import mock

from apps.referentiels.models import JourFerie
from apps.validations.models import Operation
from apps.validations.testing import D2015

from . import releves
from .models import Absence
from .saisie_mois import JOUR_HORS_MOIS, JOUR_NON_COMPTE, TYPE_HORS_GRILLE
from .test_access import member
from .test_jours_paie import MARS
from .test_jours_paie import Base as JoursBase

URL = "/api/agents/absences/saisie/"


class SaisieTests(JoursBase):
    def saisir(self, *lignes, type_=None, user=None):
        """lignes: (agent, day of March 2025...)."""
        return self.api(user or self.personnel).post(URL, {
            "mois": "2025-03",
            "type": (type_ or self.injustifiee).pk,
            "lignes": [{"agent": agent.pk, "jours": [f"2025-03-{j:02d}" for j in jours]}
                       for agent, *jours in lignes],
        }, format="json")  # fmt: skip

    def periodes(self, agent=None):
        rows = Absence.objects.filter(agent=agent or self.lui).order_by("date_debut")
        return [(r.date_debut.day, r.date_fin.day) for r in rows]

    def test_a_sunday_joins_an_unclicked_saturday_separates(self):
        response = self.saisir((self.lui, 10, 7, 8), (self.elle, 7, 10))
        self.assertEqual((response.status_code, response.json()), (201, {"absences": 3}))
        self.assertEqual(self.periodes(), [(7, 10)])
        self.assertEqual(self.periodes(self.elle), [(7, 7), (10, 10)])
        row = Absence.objects.filter(agent=self.lui).get()
        self.assertEqual((row.statut, row.operation.auteur, row.cree_par),
                         ("soumise", self.personnel, self.personnel))  # fmt: skip

    def test_a_holiday_joins(self):
        JourFerie.objects.create(nom="Deuil", jour=12, mois=3, annee=2025, date_ouverture=D2015)
        self.saisir((self.lui, 11, 13))
        self.assertEqual(self.periodes(), [(11, 13)])
        response = self.saisir((self.elle, 12))
        self.assertEqual(response.json()["agents"][0]["erreurs"],
                         [JOUR_NON_COMPTE.format(jour="12/03/2025")])  # fmt: skip

    def test_one_refused_row_saves_nothing_and_says_why(self):
        self.injustifier(date(2025, 3, 11))
        avant = Operation.objects.count()
        response = self.saisir((self.elle, 11), (self.lui, 4, 11))
        self.assertEqual(response.status_code, 400)
        (refus,) = response.json()["agents"]
        self.assertEqual(refus["agent"], self.lui.pk)
        self.assertIn("Absence injustifiée", refus["erreurs"][0])
        self.assertEqual((Absence.objects.count(), Operation.objects.count()), (1, avant))

    def test_the_rules_of_the_fiche(self):
        sans_contrat = self.agent("Sans contrat")
        self.assertEqual(self.saisir((sans_contrat, 11)).status_code, 400)
        self.assertEqual(self.saisir((self.lui, 9)).status_code, 400)  # a Sunday
        response = self.api(self.personnel).post(URL, {
            "mois": "2025-03", "type": self.injustifiee.pk,
            "lignes": [{"agent": self.lui.pk, "jours": ["2025-04-01"]}],
        }, format="json")  # fmt: skip
        self.assertEqual(response.json()["agents"][0]["erreurs"],
                         [JOUR_HORS_MOIS.format(jour="01/04/2025")])  # fmt: skip
        self.assertEqual(self.saisir((self.lui, 11), (self.lui, 12)).status_code, 400)
        self.assertFalse(Absence.objects.exists())

    def test_types_kept_on_the_fiche(self):
        for type_ in (self.maladie, self.maternite, self.conge):
            with self.subTest(type=type_.nom):
                response = self.saisir((self.elle, 11), type_=type_)
                self.assertEqual(response.json(), {"type": [TYPE_HORS_GRILLE]})

    def test_a_type_without_validation_is_recorded_at_once(self):
        self.assertEqual(self.saisir((self.lui, 11), type_=self.libre).status_code, 201)
        self.assertEqual(Absence.objects.get().statut, "validee")

    def test_nothing_kept_when_the_author_has_no_superior(self):
        with mock.patch("apps.validations.circuit.validateurs", return_value=[]):
            self.assertEqual(self.saisir((self.lui, 11)).status_code, 400)
        self.assertFalse(Absence.objects.exists())

    def test_the_grid(self):
        self.injustifier(date(2025, 2, 27), date(2025, 3, 4))
        api = self.api(self.personnel)
        body = api.get(URL, {"mois": "2025-03", "unite": self.bcar.pk}).json()
        noms = [a["id"] for a in body["agents"]]
        self.assertIn(self.lui.pk, noms)
        self.assertNotIn(self.attache_baut.agent.pk, noms)
        (absence,) = next(a for a in body["agents"] if a["id"] == self.lui.pk)["absences"]
        self.assertEqual((absence["date_debut"], absence["statut"]), ("2025-02-27", "validee"))
        types = {t["nom"] for t in body["types"]}
        self.assertIn("Absence injustifiée", types)
        self.assertFalse({"Maladie", "Maternité", "Congé annuel"} & types)
        self.assertFalse(body["releve_soumis"])
        releves.soumettre(MARS, self.personnel)
        self.assertTrue(
            api.get(URL, {"mois": "2025-03", "unite": self.bcar.pk}).json()["releve_soumis"]
        )
        self.assertEqual(api.get(URL, {"mois": "2025-03"}).status_code, 400)
        self.assertNotIn("Repos", str(body))

    def test_access(self):
        for groupe in ("Rémunération", "Direction RH", "Gestion de carrière", "Auditeur"):
            with self.subTest(groupe=groupe):
                user = member(groupe, groupe)
                self.assertEqual(self.saisir((self.lui, 11), user=user).status_code, 403)
                lecture = self.api(user).get(URL, {"unite": self.bcar.pk})
                self.assertEqual(lecture.status_code, 403)
        chef = member("chef", "Chef de service — Administration du personnel")
        self.assertEqual(self.api(chef).get(URL, {"unite": self.bcar.pk}).status_code, 200)
