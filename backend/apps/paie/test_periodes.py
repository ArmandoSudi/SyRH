"""Pay periods and their closing. See specs/2026-12-15-pay-period."""

from datetime import date
from threading import Barrier, Thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase

from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import Operation, RegleApprobation, StatutOperation, TypeOperation
from apps.validations.testing import Hierarchie, unite

from . import periodes
from .models import (
    PERIODE_CLOTUREE,
    PERIODE_EXISTE,
    PERIODE_PREMIER_JOUR,
    CloturePaie,
    EtatPeriode,
    PeriodePaie,
)

NOV = date(2026, 11, 1)
DEC = date(2026, 12, 1)
JAN = date(2027, 1, 1)
S = StatutOperation
E = EtatPeriode
MOTIF = "Le total ne correspond pas."


def message(call) -> str:
    try:
        call()
    except ValidationError as error:
        return " ".join(error.messages)
    raise AssertionError("no ValidationError")


class PaieHierarchie(Hierarchie):
    """The service Rémunération under the DRH: its chef and an attaché."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.srem = unite("SREM", "service", cls.drh)
        cls.chef_rem = cls.personne(
            "chef_rem", cls.srem, cls.f_cs, "Chef de service — Rémunération"
        )
        cls.agent_rem = cls.personne("agent_rem", cls.srem, cls.f_atb, "Rémunération")

    def en_cours(self, mois=NOV) -> PeriodePaie:
        return periodes.demarrer(periodes.ouvrir(mois, self.agent_rem), self.agent_rem)

    def clore(self, periode) -> PeriodePaie:
        operation = periodes.soumettre(periode, self.agent_rem).operation
        services.valider(operation, self.chef_rem)
        services.valider(operation, self.directeur)
        return self.lire(periode)

    def lire(self, periode) -> PeriodePaie:
        return PeriodePaie.objects.get(pk=periode.pk)


class OpeningTests(PaieHierarchie):
    """B1 to B3."""

    def test_a_month_is_opened_once_on_its_first_day(self):
        periode = periodes.ouvrir(NOV, self.agent_rem)
        self.assertEqual(periode.etat, E.OUVERTE)
        self.assertEqual(message(lambda: periodes.ouvrir(NOV, self.agent_rem)), PERIODE_EXISTE)
        self.assertEqual(
            message(lambda: periodes.ouvrir(date(2026, 12, 2), self.agent_rem)),
            PERIODE_PREMIER_JOUR,
        )
        for mois in (NOV, date(2026, 12, 2)):
            with self.assertRaises(IntegrityError), transaction.atomic():
                PeriodePaie.objects.create(mois=mois)

    def test_audited_and_never_deleted(self):
        periode = periodes.ouvrir(NOV, self.agent_rem)
        entree = EntreeAudit.objects.filter(module="paie").latest("pk")
        self.assertEqual((entree.auteur, entree.objet_libelle), (self.agent_rem, "Paie 11/2026"))
        with self.assertRaises(PermissionError):
            periode.delete()

    def test_the_next_month_is_the_one_after_the_last(self):
        self.assertIsNone(periodes.prochain_mois())
        self.en_cours(NOV)
        self.assertEqual(periodes.prochain_mois(), DEC)
        for mois in (JAN, date(2026, 10, 1)):
            self.assertIn(
                "de décembre 2026", message(lambda mois=mois: periodes.ouvrir(mois, self.agent_rem))
            )
        periodes.ouvrir(DEC, self.agent_rem)
        self.assertIn(
            "de décembre 2026 est déjà ouvert",
            message(lambda: periodes.ouvrir(JAN, self.agent_rem)),
        )

    def test_a_month_starts_once_the_one_before_is_closed(self):
        novembre = self.en_cours(NOV)
        self.assertEqual(novembre.etat, E.EN_COURS)
        self.assertEqual(
            message(lambda: periodes.demarrer(novembre, self.agent_rem)), periodes.DEJA_DEMARREE
        )
        periodes.soumettre(novembre, self.agent_rem)
        decembre = periodes.ouvrir(DEC, self.agent_rem)
        self.assertIn(
            "de novembre 2026 doit d'abord être clôturé",
            message(lambda: periodes.demarrer(decembre, self.agent_rem)),
        )
        operation = self.lire(novembre).cloture.operation
        services.valider(operation, self.chef_rem)
        services.valider(operation, self.directeur)
        self.assertEqual(periodes.demarrer(decembre, self.agent_rem).etat, E.EN_COURS)


class ClosingTests(PaieHierarchie):
    """B4 to B9, P3."""

    def test_the_chef_validates_then_the_direction_approves(self):
        periode = self.en_cours()
        operation = periodes.soumettre(periode, self.agent_rem).operation
        self.assertIsNone(operation.agent)
        self.assertEqual(operation.statut, S.SOUMISE)
        self.assertEqual(services.valider(operation, self.chef_rem).statut, S.A_APPROUVER)
        self.assertEqual(self.lire(periode).etat, E.EN_COURS)
        services.valider(operation, self.directeur)
        self.assertEqual(self.lire(periode).etat, E.CLOTUREE)

    def test_the_rule_off_the_chef_closes(self):
        regle = RegleApprobation.objects.get(type_operation=TypeOperation.CLOTURE_PAIE)
        self.assertTrue(regle.approbation_direction_rh)
        regle.approbation_direction_rh = False
        regle.save()
        periode = self.en_cours()
        services.valider(periodes.soumettre(periode, self.agent_rem).operation, self.chef_rem)
        self.assertEqual(self.lire(periode).etat, E.CLOTUREE)

    def test_submitted_by_the_chef_the_directeur_closes_at_once(self):
        periode = self.en_cours()
        services.valider(periodes.soumettre(periode, self.chef_rem).operation, self.directeur)
        self.assertEqual(self.lire(periode).etat, E.CLOTUREE)

    def test_neither_the_author_nor_another_service_decides(self):
        operation = periodes.soumettre(self.en_cours(), self.agent_rem).operation
        for user in (self.agent_rem, self.chef_service):
            with self.assertRaises(PermissionDenied):
                services.valider(operation, user)
            with self.assertRaises(PermissionDenied):
                services.rejeter(operation, user, MOTIF)

    def test_rejected_by_the_chef_or_the_direction_then_submitted_again(self):
        periode = self.en_cours()
        premiere = periodes.soumettre(periode, self.agent_rem)
        services.rejeter(premiere.operation, self.chef_rem, MOTIF)
        self.assertEqual(self.lire(periode).etat, E.EN_COURS)
        self.assertEqual(periodes.verifier_modifiable(periode), periode)
        self.assertEqual(
            message(lambda: services.soumettre(premiere.operation, self.agent_rem)),
            periodes.REJETEE,
        )

        deuxieme = periodes.soumettre(periode, self.agent_rem)
        services.valider(deuxieme.operation, self.chef_rem)
        services.rejeter(deuxieme.operation, self.directeur, MOTIF)
        troisieme = periodes.soumettre(periode, self.chef_rem)
        self.assertEqual(
            list(CloturePaie.objects.order_by("pk").values_list("pk", "remplace")),
            [(premiere.pk, True), (deuxieme.pk, True), (troisieme.pk, False)],
        )
        self.assertEqual(premiere.operation.decisions.latest("pk").motif, MOTIF)

    def test_what_cannot_be_submitted_cannot_be_changed_either(self):
        periode = periodes.ouvrir(NOV, self.agent_rem)

        def refuse(attendu):
            for action in (
                lambda: periodes.soumettre(periode, self.agent_rem),
                lambda: periodes.verifier_modifiable(periode),
            ):
                self.assertEqual(message(action), attendu)

        refuse(periodes.NON_DEMARREE)
        periodes.demarrer(periode, self.agent_rem)
        operation = periodes.soumettre(periode, self.agent_rem).operation
        refuse(periodes.EN_CIRCUIT)
        services.valider(operation, self.chef_rem)
        refuse(periodes.EN_CIRCUIT)
        services.valider(operation, self.directeur)
        refuse(PERIODE_CLOTUREE)
        self.assertEqual(Operation.objects.count(), 1)

    def test_a_closed_month_is_never_saved_nor_deleted(self):
        ancien = self.en_cours()  # read before the closing
        periode = self.clore(ancien)
        for objet in (periode, ancien):
            with self.assertRaisesMessage(PermissionError, PERIODE_CLOTUREE):
                objet.save()
            with self.assertRaises(PermissionError):
                objet.delete()
        cloture = periode.cloture
        with self.assertRaises(PermissionError):
            cloture.save()
        with self.assertRaises(PermissionError):
            cloture.delete()

    def test_a_started_month_is_not_changed_by_hand(self):
        periode = self.en_cours()
        periode.demarree_le = None
        with self.assertRaises(PermissionError):
            periode.save()

    def test_the_states_of_a_list_take_no_query_per_row(self):
        self.clore(self.en_cours(NOV))
        self.en_cours(DEC)
        periodes.ouvrir(JAN, self.agent_rem)
        with self.assertNumQueries(3):  # periods, closings, operations
            etats = [p.etat for p in PeriodePaie.objects.prefetch_related("clotures__operation")[:]]
        self.assertEqual(etats, [E.OUVERTE, E.EN_COURS, E.CLOTUREE])


class ConcurrentSubmissionTests(TransactionTestCase):
    """B7: of two submissions at the same time, one is refused."""

    def test_one_of_two_is_refused(self):
        auteur = get_user_model().objects.create_user("remuneration", password="x")
        periode = periodes.demarrer(periodes.ouvrir(NOV, auteur), auteur)
        depart = Barrier(2, timeout=10)
        resultats = []

        def circuit(operation, user):
            operation.statut = S.SOUMISE
            operation.save()
            return operation

        def soumettre():
            try:
                depart.wait()
                periodes.soumettre(periode, auteur)
                resultats.append("soumise")
            except ValidationError as error:
                resultats.append(error.messages[0])
            finally:
                connection.close()

        with patch.object(periodes.services, "soumettre", circuit):
            fils = [Thread(target=soumettre) for _ in range(2)]
            for fil in fils:
                fil.start()
            for fil in fils:
                fil.join(timeout=20)
        self.assertCountEqual(resultats, ["soumise", periodes.EN_CIRCUIT])
        self.assertEqual(CloturePaie.objects.count(), 1)
