"""The end of a dependant's status. See specs/2026-11-27-end-of-dependant-status (D1 to D5,
D10)."""

from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.validations.models import Operation, StatutOperation

from .models import (
    CONJOINT_UNIQUE,
    FIN_AUTRE_AGENT,
    FIN_DEJA,
    FIN_FUTURE,
    FIN_MOTIF_ENFANT,
    FIN_MOTIF_EPOUSE,
    FIN_NEVER_DELETED,
    FIN_NON_VALIDE,
    FIN_UN_DEPENDANT,
    FinDependance,
)
from .test_access import member
from .test_affectations import errors_of
from .test_conjoint import agent, epouse
from .test_enfant import enfant

M = FinDependance.Motif


def valider(row, statut=StatutOperation.VALIDEE):
    """Put the row under an operation with this status (validated by default)."""
    operation = Operation.objects.create(type_operation="mariage", agent=row.agent, statut=statut)
    type(row)._base_manager.filter(pk=row.pk).update(operation=operation)
    row.refresh_from_db()
    return row


def fin(row, motif, jour, **values):
    champ = "conjoint" if row._meta.model_name == "conjoint" else "enfant"
    return FinDependance(agent=row.agent, motif=motif, date_fin=jour, **{champ: row}, **values)


class FinDependanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.homme = agent("A/1")
        cls.user = member("personnel", "Administration du personnel")

    def setUp(self):
        self.epouse = epouse(self.homme)
        self.epouse.save()  # entered before the workflow: validated
        self.enfant = enfant(self.homme)
        self.enfant.save()

    def test_saved_for_a_wife_and_a_child_and_audited(self):
        row = fin(self.epouse, M.DIVORCE, date(2020, 5, 4), cree_par=self.user)
        row.save()
        self.assertEqual(str(row), "Fin de qualité de dépendant : Mbuyi Kanku Ruth, épouse de "
                                   "A/1 (divorce)")  # fmt: skip
        self.assertEqual((row.evenement, row.date_evenement), ("fin_dependance", date(2020, 5, 4)))
        self.assertEqual(self.epouse.fin, row)
        fin(self.enfant, M.MARIAGE_ENFANT, date(2024, 1, 1)).save()
        entry = EntreeAudit.objects.get(table__model="findependance", objet_id=row.pk)
        self.assertEqual((entry.auteur, entry.module), (self.user, "agents"))

    def test_the_cause_allowed_for_the_dependant(self):
        self.assertEqual(errors_of(fin(self.enfant, M.DIVORCE, date(2020, 1, 1)).save),
                         {"motif": [FIN_MOTIF_ENFANT]})  # fmt: skip
        self.assertEqual(errors_of(fin(self.epouse, M.MARIAGE_ENFANT, date(2020, 1, 1)).save),
                         {"motif": [FIN_MOTIF_EPOUSE]})  # fmt: skip
        self.assertEqual(
            errors_of(
                FinDependance(agent=self.homme, motif=M.DECES, date_fin=date(2020, 1, 1)).save
            ),
            {"__all__": [FIN_UN_DEPENDANT]},
        )
        both = fin(self.epouse, M.DECES, date(2020, 1, 1), enfant=self.enfant)
        self.assertIn(FIN_UN_DEPENDANT, errors_of(both.save)["__all__"])
        sans = FinDependance(agent=self.homme, motif=M.DECES, date_fin=date(2020, 1, 1))
        for row in (fin(self.enfant, M.DIVORCE, date(2020, 1, 1)),
                    fin(self.epouse, M.MARIAGE_ENFANT, date(2020, 1, 1)), sans):  # fmt: skip
            with (
                self.subTest(row=row.motif),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                FinDependance._base_manager.bulk_create([row])

    def test_one_end_of_a_validated_dependant_of_this_agent(self):
        fin(self.epouse, M.DECES, date(2020, 1, 1)).save()
        self.assertEqual(errors_of(fin(self.epouse, M.DIVORCE, date(2021, 1, 1)).save),
                         {"conjoint": [FIN_DEJA]})  # fmt: skip
        with self.assertRaises(IntegrityError), transaction.atomic():
            FinDependance._base_manager.bulk_create([fin(self.epouse, M.DIVORCE, date(2021, 1, 1))])
        brouillon_row = enfant(self.homme, prenom="Brouillon2")
        brouillon_row.save()
        brouillon = valider(brouillon_row, StatutOperation.BROUILLON)
        self.assertEqual(errors_of(fin(brouillon, M.DECES, date(2020, 1, 1)).save),
                         {"enfant": [FIN_NON_VALIDE]})  # fmt: skip
        autre = fin(self.enfant, M.DECES, date(2020, 1, 1))
        autre.agent = agent("A/2")
        self.assertEqual(errors_of(autre.save), {"enfant": [FIN_AUTRE_AGENT]})

    def test_dates(self):
        demain = timezone.localdate() + timedelta(days=1)
        self.assertEqual(errors_of(fin(self.epouse, M.DECES, demain).save),
                         {"date_fin": [FIN_FUTURE]})  # fmt: skip
        avant = errors_of(fin(self.epouse, M.DECES, date(2009, 1, 1)).save)["date_fin"][0]
        self.assertIn("le mariage (14/08/2010)", avant)
        avant = errors_of(fin(self.enfant, M.DECES, date(2011, 1, 1)).save)["date_fin"][0]
        self.assertIn("la naissance (04/03/2012)", avant)

    def test_fixed_and_never_deleted(self):
        row = fin(self.epouse, M.DECES, date(2020, 1, 1))
        row.save()
        row.date_fin = date(2020, 2, 1)
        row.save()  # the date can be corrected
        row.conjoint = None
        row.enfant = self.enfant
        self.assertIn("__all__", errors_of(row.save))
        with self.assertRaisesMessage(PermissionError, FIN_NEVER_DELETED):
            FinDependance.objects.get(pk=row.pk).delete()


class RemarriageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.homme = agent("A/1")

    def test_a_new_wife_once_the_first_has_a_validated_end(self):
        premiere = epouse(self.homme)
        premiere.save()
        nouvelle = dict(nom="Kabedi", date_naissance=date(1990, 1, 1))

        def seconde(jour):
            return errors_of(epouse(self.homme, **nouvelle, date_mariage=jour).save)

        self.assertEqual(seconde(date(2022, 1, 1)),
                         {"agent": [CONJOINT_UNIQUE]})  # fmt: skip
        divorce = fin(premiere, M.DIVORCE, date(2020, 6, 1))
        divorce.save()
        valider(divorce, StatutOperation.SOUMISE)  # an end under validation is not enough
        self.assertEqual(seconde(date(2022, 1, 1)),
                         {"agent": [CONJOINT_UNIQUE]})  # fmt: skip
        valider(divorce)
        avant = seconde(date(2019, 1, 1))
        self.assertIn("01/06/2020", avant["date_mariage"][0])
        epouse(self.homme, **nouvelle, date_mariage=date(2022, 1, 1)).save()
        self.assertEqual(self.homme.conjoints.count(), 2)
