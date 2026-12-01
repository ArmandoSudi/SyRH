"""Promotions and échelon advancements: the record. See specs/2026-12-01-promotions."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Categorie, Grade
from apps.validations.models import StatutOperation, TypeOperation

from .models import (
    CLASSEMENT_EN_COURS,
    CLASSEMENT_PAS_DERNIER,
    CLASSEMENT_PAS_SUPERIEUR,
    DECISION_FUTURE,
    DECISION_INCOMPLETE,
    DECISION_REQUISE,
    Classement,
    rang_echelon,
)
from .test_affectations import D2015, errors_of
from .test_classements import Base as ClassementsBase
from .test_classements import echelon
from .validation import ajuster_type, ouvrir_operation

EMBAUCHE = date(2020, 3, 1)
DECIDE = date(2023, 1, 10)


class Base(ClassementsBase):
    """Grade A2 (catégorie A, rank 3) with échelons 1 and 3; a higher grade A1 and a
    lower A3 in the same catégorie; a lower catégorie B and a higher catégorie C.
    The agent was hired in A2 échelon 1."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cat_a = cls.a2.categorie
        cls.a1 = Grade.objects.create(
            code="A1", nom="Attaché principal", categorie=cat_a, rang=3, date_ouverture=D2015
        )
        cls.a3 = Grade.objects.create(
            code="A3", nom="Attaché adjoint", categorie=cat_a, rang=1, date_ouverture=D2015
        )
        cat_b = Categorie.objects.create(code="B", nom="Maîtrise", rang=2, date_ouverture=D2015)
        cat_c = Categorie.objects.create(code="C", nom="Direction", rang=4, date_ouverture=D2015)
        cls.b1 = Grade.objects.create(
            code="B1", nom="Agent", categorie=cat_b, rang=9, date_ouverture=D2015
        )
        cls.c1 = Grade.objects.create(
            code="C1", nom="Directeur", categorie=cat_c, rang=1, date_ouverture=D2015
        )
        cls.a1e1 = echelon(cls.a1, 1)
        cls.a3e5 = echelon(cls.a3, 5)
        cls.b1e9 = echelon(cls.b1, 9)
        cls.c1e1 = echelon(cls.c1, 1)
        cls.user = get_user_model().objects.create_user("carriere", password="x")

    def setUp(self):
        self.embauche = Classement.objects.create(
            agent=self.agent, echelon=self.e1, date_effet=EMBAUCHE
        )

    def nouveau(self, jour, echelon, reference="", decide=None):
        row = Classement(
            agent=self.agent, echelon=echelon, date_effet=jour, reference_decision=reference,
            date_decision=decide, cree_par=self.user, modifie_par=self.user,
        )  # fmt: skip
        row.circuit = True
        return row

    def changer(self, jour, echelon, reference="", decide=None):
        """Enter a change as the HR screen does: checked, saved, its operation opened."""
        row = self.nouveau(jour, echelon, reference, decide)
        row.full_clean()
        row.save()
        ouvrir_operation(row, self.user)
        return Classement.objects.select_related("operation").get(pk=row.pk)

    def statut(self, row, statut):
        row.operation.statut = statut
        row.operation.save()


class DecisionTests(Base):
    def test_saved_with_its_decision_and_audited(self):
        row = self.changer(date(2023, 1, 1), self.a1e1, " DEC/2023/014 ", DECIDE)
        self.assertEqual(row.reference_decision, "DEC/2023/014")
        self.assertEqual(row.date_decision, DECIDE)
        entry = EntreeAudit.objects.get(
            table__model="classement", objet_id=row.pk, action="creation"
        )
        self.assertEqual(entry.auteur, self.user)
        self.assertIn("reference_decision", [c["champ"] for c in entry.changements])

    def test_promotion_without_decision_is_refused(self):
        row = self.nouveau(date(2023, 1, 1), self.a1e1)
        self.assertEqual(
            errors_of(row.full_clean),
            {
                "reference_decision": [DECISION_REQUISE.format(champ="référence")],
                "date_decision": [DECISION_REQUISE.format(champ="date")],
            },
        )

    def test_advancement_without_decision_is_accepted(self):
        row = self.changer(date(2023, 1, 1), self.e3)
        self.assertEqual(row.operation.type_operation, TypeOperation.AVANCEMENT)

    def test_one_decision_field_needs_the_other(self):
        for reference, decide, field, champ in (
            ("DEC/1", None, "date_decision", "date"),
            ("", DECIDE, "reference_decision", "référence"),
        ):
            with self.subTest(field=field):
                row = self.nouveau(date(2023, 1, 1), self.e3, reference, decide)
                self.assertEqual(
                    errors_of(row.full_clean), {field: [DECISION_INCOMPLETE.format(champ=champ)]}
                )

    def test_database_refuses_half_a_decision(self):
        row = Classement(agent=self.agent, echelon=self.e3, date_effet=date(2023, 1, 1),
                         reference_decision="DEC/1")  # fmt: skip
        with self.assertRaises(IntegrityError), transaction.atomic():
            Classement._base_manager.bulk_create([row])

    def test_decision_in_the_future_is_refused(self):
        demain = timezone.localdate() + timedelta(days=1)
        row = self.nouveau(date(2023, 1, 1), self.a1e1, "DEC/1", demain)
        self.assertEqual(errors_of(row.full_clean), {"date_decision": [DECISION_FUTURE]})

    def test_retroactive_and_future_effective_dates_are_accepted(self):
        retro = self.changer(date(2021, 1, 1), self.e3)
        self.statut(retro, StatutOperation.VALIDEE)
        futur = self.changer(timezone.localdate() + timedelta(days=400), self.a1e1, "DEC/2", DECIDE)
        self.assertEqual(futur.operation.type_operation, TypeOperation.PROMOTION)

    def test_rows_outside_the_workflow_need_no_decision(self):
        # Scripts, imports and the demo data (promotions D4).
        row = Classement.objects.create(
            agent=self.agent, echelon=self.a1e1, date_effet=date(2023, 1, 1)
        )
        self.assertEqual(row.reference_decision, "")


class UpwardTests(Base):
    def test_rank_reads_category_grade_then_echelon(self):
        self.assertLess(rang_echelon(self.b1e9), rang_echelon(self.a3e5))
        self.assertLess(rang_echelon(self.a3e5), rang_echelon(self.e1))
        self.assertLess(rang_echelon(self.e1), rang_echelon(self.e3))
        self.assertLess(rang_echelon(self.e3), rang_echelon(self.a1e1))
        self.assertLess(rang_echelon(self.a1e1), rang_echelon(self.c1e1))

    def test_higher_classifications_are_accepted(self):
        for echelon_, genre in (
            (self.e3, TypeOperation.AVANCEMENT),
            (self.a1e1, TypeOperation.PROMOTION),
            (self.c1e1, TypeOperation.PROMOTION),
        ):
            with self.subTest(echelon=str(echelon_)):
                row = self.nouveau(date(2023, 1, 1), echelon_, "DEC/1", DECIDE)
                row.full_clean()
                self.assertEqual(row.genre_changement(), genre)

    def test_equal_or_lower_classifications_are_refused(self):
        message = CLASSEMENT_PAS_SUPERIEUR.format(precedent=self.e1)
        for echelon_ in (self.e1, self.a3e5, self.b1e9):
            with self.subTest(echelon=str(echelon_)):
                row = self.nouveau(date(2023, 1, 1), echelon_, "DEC/1", DECIDE)
                self.assertEqual(errors_of(row.full_clean).get("echelon"), [message])

    def test_hiring_and_script_rows_are_not_checked(self):
        # A script may record a lower row: only workflow entries are checked (D3).
        row = Classement.objects.create(
            agent=self.agent, echelon=self.a3e5, date_effet=date(2023, 1, 1)
        )
        self.assertIsNone(row.operation)

    def test_previous_row_includes_pending_but_not_rejected(self):
        pending = self.changer(date(2023, 1, 1), self.e3)
        self.statut(pending, StatutOperation.SOUMISE)
        row = self.nouveau(date(2024, 1, 1), self.e3)
        self.assertEqual(row.precedent(), pending)
        self.statut(pending, StatutOperation.REJETEE)
        self.assertEqual(row.precedent(), self.embauche)


class HistoryTests(Base):
    def test_a_change_goes_after_the_latest_row(self):
        later = self.changer(date(2023, 1, 1), self.e3)
        self.statut(later, StatutOperation.VALIDEE)
        row = self.nouveau(date(2022, 7, 1), self.a1e1, "DEC/1", DECIDE)
        self.assertEqual(
            errors_of(row.full_clean).get("date_effet"),
            [CLASSEMENT_PAS_DERNIER.format(dernier="01/01/2023")],
        )

    def test_a_second_change_waits_while_one_is_in_progress(self):
        first = self.changer(date(2023, 1, 1), self.e3)
        message = CLASSEMENT_EN_COURS.format(encours=f"{self.e3} au 01/01/2023")
        for statut in (StatutOperation.BROUILLON, StatutOperation.SOUMISE,
                       StatutOperation.A_APPROUVER):  # fmt: skip
            with self.subTest(statut=statut):
                self.statut(first, statut)
                row = self.nouveau(date(2024, 1, 1), self.a1e1, "DEC/1", DECIDE)
                self.assertEqual(errors_of(row.full_clean).get("__all__"), [message])

    def test_a_rejected_change_does_not_block(self):
        first = self.changer(date(2023, 1, 1), self.e3)
        self.statut(first, StatutOperation.REJETEE)
        self.changer(date(2024, 1, 1), self.a1e1, "DEC/1", DECIDE)

    def test_correcting_a_draft_is_not_blocked_by_itself(self):
        row = self.changer(date(2023, 1, 1), self.e3)
        row.reference_decision, row.date_decision = "DEC/9", DECIDE
        row.full_clean()
        row.save()


class OperationTypeTests(Base):
    def test_kind_opens_the_matching_operation(self):
        row = self.changer(date(2023, 1, 1), self.a1e1, "DEC/1", DECIDE)
        self.assertEqual(row.operation.type_operation, TypeOperation.PROMOTION)
        self.assertEqual(row.operation.statut, StatutOperation.BROUILLON)

    def test_correcting_the_grade_switches_the_type(self):
        row = self.changer(date(2023, 1, 1), self.a1e1, "DEC/1", DECIDE)
        row.echelon = self.e3
        row.save()
        ajuster_type(row, self.user)
        row.operation.refresh_from_db()
        self.assertEqual(row.operation.type_operation, TypeOperation.AVANCEMENT)

    def test_a_promotion_correction_still_needs_its_decision(self):
        row = self.changer(date(2023, 1, 1), self.e3)
        row.echelon = self.a1e1
        self.assertEqual(set(errors_of(row.full_clean)), {"reference_decision", "date_decision"})


class GridReplacementTests(Base):
    """A grade replaced at a date keeps its code: moving to its new grid is an
    advancement (promotions D2), as for the demo AT2 of 2025."""

    def test_new_grid_of_the_same_grade_is_an_advancement(self):
        cat = self.a2.categorie
        ancien = Grade.objects.create(code="R", nom="Rédacteur", categorie=cat, rang=5,
                                      date_ouverture=D2015,
                                      date_fermeture=date(2022, 1, 1))  # fmt: skip
        nouveau = Grade.objects.create(code="R", nom="Rédacteur (grille 2022)", categorie=cat,
                                       rang=6, date_ouverture=date(2022, 1, 1))  # fmt: skip
        self.embauche.echelon = echelon(ancien, 1, fin=date(2022, 1, 1))
        self.embauche.save()
        row = self.changer(date(2023, 1, 1), echelon(nouveau, 2, debut=date(2022, 1, 1)))
        self.assertEqual(row.genre_changement(), TypeOperation.AVANCEMENT)
        self.assertEqual(row.operation.type_operation, TypeOperation.AVANCEMENT)
