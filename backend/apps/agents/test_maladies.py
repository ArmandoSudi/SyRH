"""Maternity and sick leave. See specs/2026-12-07-maternity-sickness (validation A1 to A4)."""

import importlib
from datetime import date, timedelta

from django.apps import apps as django_apps
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import (
    NATURE_CONGE,
    NATURE_SANS_DUREE,
    TypeAbsence,
    TypeContrat,
)
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import absences
from .absences import PAS_VALIDEE_NAISSANCE
from .models import (
    MATERNITE_FEMME,
    NAISSANCE_ELOIGNEE,
    NAISSANCE_FUTURE,
    NAISSANCE_HORS_MATERNITE,
    Absence,
    Agent,
    Contrat,
)
from .test_absence_api import Base as ApiBase
from .test_absences import errors_of
from .test_access import member

TODAY = timezone.localdate()


class Base(ApiBase):
    """attache's agent is a woman, juriste's a man; « Maladie » and « Maternité » carry their
    nature."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.maladie.nature = "maladie"
        cls.maladie.save()
        cls.maternite = TypeAbsence.objects.create(
            code="TMAT", nom="Maternité", nature="maternite", effet_paie="transport_retenu",
            type_document=cls.cmd, duree_max=3, unite_duree="mois", date_ouverture=D2015,
        )  # fmt: skip
        cls.elle = cls.attache.agent
        cls.elle.sexe = Agent.Sexe.FEMININ
        cls.elle.save()
        cls.lui = cls.juriste.agent

    def conge_maternite(self, debut=date(2025, 3, 10), fin=None, **extra) -> Absence:
        return self.absence(self.maternite, debut, fin, agent=self.elle, **extra)


class NatureTests(Base):
    def test_needs_a_duration_and_never_counts_against_leave(self):
        row = TypeAbsence(code="X", nom="X", nature="maladie", date_ouverture=D2015)
        self.assertEqual(errors_of(row)["duree_max"], [NATURE_SANS_DUREE])
        row.duree_max, row.unite_duree, row.compte_conge = 3, "mois", True
        self.assertEqual(errors_of(row)["compte_conge"], [NATURE_CONGE])

    def test_fixed_once_used(self):
        self.absenter(self.maladie, statut=S.BROUILLON)
        row = TypeAbsence.objects.get(pk=self.maladie.pk)
        row.nature = "ordinaire"
        self.assertIn("nature", errors_of(row))

    def test_the_seeded_types_are_marked_and_one_without_duration_left(self):
        natures = dict(TypeAbsence.objects.values_list("code", "nature"))
        self.assertEqual((natures["MAL"], natures["MAT"], natures["CA"]),
                         ("maladie", "maternite", "ordinaire"))  # fmt: skip
        row = TypeAbsence.objects.get(code="MAL")
        row.nature, row.duree_max, row.unite_duree = "ordinaire", None, ""
        row.save()
        migration = importlib.import_module(
            "apps.referentiels.migrations.0030_nature_maladie_maternite"
        )
        migration.marquer(django_apps, None)
        row.refresh_from_db()
        self.assertEqual(row.nature, "ordinaire")


class MaterniteTests(Base):
    """A1."""

    def test_refused_for_a_male_agent(self):
        row = self.absence(self.maternite, agent=self.lui)
        self.assertEqual(errors_of(row)["type"], [MATERNITE_FEMME])

    def test_the_last_day_is_three_months_later_whatever_is_sent(self):
        for debut, fin in (
            (date(2025, 3, 10), date(2025, 6, 9)),
            (date(2025, 11, 30), date(2026, 2, 28)),  # no 30 February
            (date(2023, 11, 30), date(2024, 2, 29)),
            (date(2024, 2, 29), date(2024, 5, 28)),
        ):
            for envoye in (None, debut):
                with self.subTest(debut=debut, envoye=envoye):
                    row = self.conge_maternite(debut, envoye)
                    row.full_clean()
                    self.assertEqual(row.date_fin, fin)

    def test_a_contract_or_an_exit_ending_sooner_sets_the_last_day(self):
        cdd = TypeContrat.objects.create(code="TCDD", nom="CDD", duree_determinee=True,
                                         periode_essai=False, date_ouverture=D2015)  # fmt: skip
        agent = self.agent("Finissante")
        Agent.objects.filter(pk=agent.pk).update_audited(None, sexe="F")
        agent.refresh_from_db()
        for debut, fin in ((date(2025, 1, 1), date(2025, 3, 31)),
                           (date(2025, 4, 1), date(2025, 4, 30))):  # fmt: skip
            Contrat.objects.create(agent=agent, type_contrat=cdd, date_debut=debut, date_fin=fin)
        row = self.absence(self.maternite, date(2025, 3, 10), None, agent=agent)
        row.full_clean()
        self.assertEqual(row.date_fin, date(2025, 4, 30))
        self.sortir(date(2025, 5, 2))
        row = self.conge_maternite()
        row.full_clean()
        self.assertEqual(row.date_fin, date(2025, 5, 2))

    def test_birth_dates_only_on_maternity_near_it_and_not_in_the_future(self):
        row = self.absence(self.maladie, agent=self.elle, naissance=date(2025, 3, 12))
        self.assertEqual(errors_of(row)["naissance"], [NAISSANCE_HORS_MATERNITE])
        row = self.conge_maternite(naissance_prevue=date(2025, 6, 11))
        self.assertEqual(errors_of(row)["naissance_prevue"], [NAISSANCE_ELOIGNEE])
        row = self.conge_maternite(TODAY, naissance=TODAY + timedelta(days=1),
                                   naissance_prevue=TODAY + timedelta(days=1))  # fmt: skip
        self.assertEqual(errors_of(row), {"naissance": [NAISSANCE_FUTURE]})

    def test_birth_recorded_after_validation_audited_and_the_leave_kept(self):
        row = self.absenter(self.maternite, date(2025, 3, 10), None, agent=self.elle,
                            statut=S.SOUMISE)  # fmt: skip
        with self.assertRaisesMessage(ValidationError, PAS_VALIDEE_NAISSANCE):
            absences.enregistrer_naissance(row, date(2025, 4, 2), self.personnel)
        row = self.absenter(self.maternite, date(2025, 8, 1), None, agent=self.elle)
        absences.enregistrer_naissance(row, date(2025, 9, 2), self.personnel)
        row.refresh_from_db()
        self.assertEqual((row.naissance, row.date_fin), (date(2025, 9, 2), date(2025, 10, 31)))
        entree = EntreeAudit.objects.filter(table__model="absence", objet_id=row.pk).latest("pk")
        self.assertEqual([c["champ"] for c in entree.changements], ["naissance"])
        with self.assertRaises(ValidationError):
            absences.enregistrer_naissance(row, date(2024, 1, 1), self.personnel)

    def test_an_early_return_still_works(self):
        row = self.absenter(self.maternite, date(2025, 3, 10), None, agent=self.elle)
        absences.raccourcir(row, date(2025, 5, 31), self.personnel)
        row.refresh_from_db()
        self.assertEqual((row.date_fin, row.fin_effective), (date(2025, 6, 9), date(2025, 5, 31)))


class NaissanceAccessTests(Base):
    """A4: who records and reads the birth dates."""

    def setUp(self):
        self.sujet = self.elle

    def test_recorded_through_the_api_without_a_last_day(self):
        values = {"type": self.maternite.pk, "date_debut": "2025-03-10",
                  "naissance_prevue": "2025-04-01"}  # fmt: skip
        response = self.api(self.personnel).post(self.url(), values, format="json")
        self.assertEqual(response.status_code, 201, response.json())
        body = response.json()
        self.assertEqual((body["date_fin"], body["naissance_prevue"], body["nature"]),
                         ("2025-06-09", "2025-04-01", "maternite"))  # fmt: skip
        response = self.api(self.personnel).post(
            self.url(), {"type": self.conge.pk, "date_debut": "2025-09-01"}, format="json"
        )
        self.assertEqual((response.status_code, list(response.json())), (400, ["date_fin"]))

    def test_readers(self):
        row = self.absenter(self.maternite, date(2025, 3, 10), None, agent=self.elle)
        sans = ("Gestion de carrière", "Rémunération", "Formation", "Auditeur")
        avec = ("Administration du personnel", "Chef de service — Administration du personnel",
                "Social", "Chef de service — Social", "Direction RH")  # fmt: skip
        for groupe in sans + avec:
            with self.subTest(groupe=groupe):
                client = self.api(member(groupe, groupe))
                body = client.get(self.url()).json()[0]
                self.assertEqual("naissance" in body, groupe in avec)
                self.assertEqual("naissance_prevue" in body, groupe in avec)
                response = client.post(self.url(row.pk, "naissance"), {"naissance": "2025-04-02"},
                                       format="json")  # fmt: skip
                attendu = 200 if "Administration du personnel" in groupe else 403
                self.assertEqual(response.status_code, attendu)
                page = client.get("/api/agents/absences/").json()
                self.assertNotIn("naissance", page["results"][0])

    def test_hidden_from_the_audit_log_without_the_right(self):
        row = self.absenter(self.maternite, date(2025, 3, 10), None, agent=self.elle)
        absences.enregistrer_naissance(row, date(2025, 4, 2), self.personnel)
        entree = EntreeAudit.objects.filter(table__model="absence", objet_id=row.pk).latest("pk")
        for groupe, champs in (("Auditeur", []), ("Direction RH", ["naissance"])):
            body = self.api(member(groupe, groupe)).get(f"/api/audit/entrees/{entree.pk}/").json()
            self.assertEqual([c["champ"] for c in body["changements"]], champs)
