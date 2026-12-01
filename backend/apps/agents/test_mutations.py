"""Transfers and function changes: the record. See specs/2026-12-01-transfers (D1 to D7)."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.validations.models import StatutOperation, TypeOperation

from .models import (
    AFFECTATION_EN_COURS,
    AFFECTATION_INCHANGEE,
    AFFECTATION_PAS_DERNIER,
    DECISION_FUTURE,
    DECISION_INCOMPLETE,
    DECISION_REQUISE_MUTATION,
    Affectation,
)
from .test_affectations import Base as AffectationsBase
from .test_affectations import errors_of
from .validation import ouvrir_operation

EMBAUCHE = date(2022, 6, 1)
DECIDE = date(2023, 1, 10)


class Base(AffectationsBase):
    """The agent of the assignment tests, hired on 01/06/2022 as chef de service of SCAR."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = get_user_model().objects.create_user("carriere", password="x")

    def setUp(self):
        self.embauche = Affectation.objects.create(
            agent=self.agent, unite=self.svc, fonction=self.chef, date_effet=EMBAUCHE
        )

    def nouvelle(self, jour, unite=None, fonction=None, reference="DEC/1", decide=DECIDE):
        row = Affectation(
            agent=self.agent, unite=unite or self.svc, fonction=fonction or self.chef,
            date_effet=jour, reference_decision=reference, date_decision=decide,
            cree_par=self.user, modifie_par=self.user,
        )  # fmt: skip
        row.circuit = True
        return row

    def muter(self, jour, unite=None, fonction=None, reference="DEC/1", decide=DECIDE):
        row = self.nouvelle(jour, unite, fonction, reference, decide)
        row.full_clean()
        row.save()
        ouvrir_operation(row, self.user)
        return Affectation.objects.select_related("operation").get(pk=row.pk)

    def statut(self, row, statut):
        row.operation.statut = statut
        row.operation.save()


class DecisionTests(Base):
    def test_saved_with_its_decision_and_audited(self):
        row = self.muter(date(2023, 1, 1), self.bur, reference=" DEC/2023/9 ")
        self.assertEqual((row.reference_decision, row.date_decision), ("DEC/2023/9", DECIDE))
        self.assertEqual(row.operation.type_operation, TypeOperation.MUTATION)
        entry = EntreeAudit.objects.get(table__model="affectation", objet_id=row.pk,
                                        action="creation")  # fmt: skip
        self.assertEqual(entry.auteur, self.user)
        self.assertIn("reference_decision", [c["champ"] for c in entry.changements])

    def test_a_change_needs_its_decision(self):
        row = self.nouvelle(date(2023, 1, 1), self.bur, reference="", decide=None)
        self.assertEqual(
            errors_of(row.full_clean),
            {
                "reference_decision": [DECISION_REQUISE_MUTATION.format(champ="référence")],
                "date_decision": [DECISION_REQUISE_MUTATION.format(champ="date")],
            },
        )

    def test_rows_outside_the_workflow_need_none(self):
        row = Affectation.objects.create(
            agent=self.agent, unite=self.bur, fonction=self.chef, date_effet=date(2023, 1, 1)
        )
        self.assertEqual(row.reference_decision, "")

    def test_half_a_decision_is_refused(self):
        row = Affectation(agent=self.agent, unite=self.bur, fonction=self.chef,
                          date_effet=date(2023, 1, 1), date_decision=DECIDE)  # fmt: skip
        expected = {"reference_decision": [DECISION_INCOMPLETE.format(champ="référence")]}
        self.assertEqual(errors_of(row.full_clean), expected)
        row.reference_decision, row.date_decision = "DEC/1", None
        with self.assertRaises(IntegrityError), transaction.atomic():
            Affectation._base_manager.bulk_create([row])

    def test_dates(self):
        demain = timezone.localdate() + timedelta(days=1)
        futur = self.nouvelle(date(2023, 1, 1), self.bur, decide=demain)
        self.assertEqual(errors_of(futur.full_clean), {"date_decision": [DECISION_FUTURE]})
        retro = self.muter(date(2022, 7, 1), self.bur)
        self.statut(retro, StatutOperation.VALIDEE)
        self.muter(timezone.localdate() + timedelta(days=300), self.dep)


class KindTests(Base):
    def test_unit_function_or_both(self):
        cases = (
            (self.bur, self.chef, "Mutation"),
            (self.svc, self.juriste, "Changement de fonction"),
            (self.bur, self.juriste, "Mutation et changement de fonction"),
        )
        for unite, fonction, libelle in cases:
            with self.subTest(libelle):
                row = self.nouvelle(date(2023, 1, 1), unite, fonction)
                row.full_clean()
                self.assertEqual(row.genre_libelle(), libelle)
        self.assertIsNone(self.embauche.genre_libelle())

    def test_same_unit_and_function_is_refused(self):
        row = self.nouvelle(date(2023, 1, 1))
        self.assertEqual(errors_of(row.full_clean), {"__all__": [AFFECTATION_INCHANGEE]})


class HistoryTests(Base):
    def test_after_the_latest_row(self):
        later = self.muter(date(2023, 1, 1), self.bur)
        self.statut(later, StatutOperation.VALIDEE)
        row = self.nouvelle(date(2022, 9, 1), self.dep)
        self.assertEqual(errors_of(row.full_clean).get("date_effet"),
                         [AFFECTATION_PAS_DERNIER.format(dernier="01/01/2023")])  # fmt: skip

    def test_one_change_at_a_time(self):
        first = self.muter(date(2023, 1, 1), self.bur)
        message = AFFECTATION_EN_COURS.format(encours="BADM · Chef de service au 01/01/2023")
        for statut in (StatutOperation.BROUILLON, StatutOperation.SOUMISE,
                       StatutOperation.A_APPROUVER):  # fmt: skip
            with self.subTest(statut=statut):
                self.statut(first, statut)
                row = self.nouvelle(date(2024, 1, 1), self.dep)
                self.assertEqual(errors_of(row.full_clean).get("__all__"), [message])
        self.statut(first, StatutOperation.REJETEE)
        self.muter(date(2024, 1, 1), self.dep)

    def test_correcting_a_draft_keeps_its_rules(self):
        row = self.muter(date(2023, 1, 1), self.bur)
        row.reference_decision = ""
        self.assertIn("reference_decision", errors_of(row.full_clean))
        row.reference_decision = "DEC/2"
        row.full_clean()
        row.save()
