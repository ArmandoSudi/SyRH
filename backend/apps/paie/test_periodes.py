"""Pay periods, their closing and the month of the school bonus. See specs/2026-12-15-pay-period
and specs/2026-12-15-family-allowances."""

from datetime import date
from io import StringIO
from threading import Barrier, Thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre
from apps.validations import services
from apps.validations.models import Operation, RegleApprobation, StatutOperation, TypeOperation
from apps.validations.testing import Hierarchie, unite

from . import controle, periodes
from .calcul_mois import PaieDuMois
from .models import (
    PERIODE_CLOTUREE,
    PERIODE_EXISTE,
    PERIODE_PREMIER_JOUR,
    CloturePaie,
    EnTeteBulletin,
    EtatPeriode,
    PeriodePaie,
    VersementScolarite,
)
from .prestation import calculer
from .testing import soumettre_releve, transmettre
from .variables import mois_transmis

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
    """The service Rémunération under the DRH: its chef and an attaché. Its closings pay nobody:
    the staff has no grade, and test_bulletins.py checks what they save (payroll run)."""

    PAYE = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.PAYE:
            cls.enterClassContext(patch("apps.paie.calcul_mois.calculer", return_value=[]))

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.srem = unite("SREM", "service", cls.drh)
        cls.chef_rem = cls.personne(
            "chef_rem", cls.srem, cls.f_cs, "Chef de service — Rémunération"
        )
        cls.agent_rem = cls.personne("agent_rem", cls.srem, cls.f_atb, "Rémunération")

    def transmettre(self, mois=NOV) -> None:
        """The month's statement, which the closing waits for (variable items D4)."""
        if mois not in mois_transmis():
            transmettre(mois, self.attache, self.chef_bureau)

    def en_cours(self, mois=NOV) -> PeriodePaie:
        self.transmettre(mois)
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
        self.transmettre()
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
        clotures = Operation.objects.filter(type_operation=TypeOperation.CLOTURE_PAIE)
        self.assertEqual(clotures.count(), 1)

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


class StatementTests(PaieHierarchie):
    """Variable items B4, B5: the closing waits for the month's statement."""

    def demarrer(self, mois) -> PeriodePaie:
        """In progress, without the statement en_cours() gives."""
        return periodes.demarrer(periodes.ouvrir(mois, self.agent_rem), self.agent_rem)

    def test_not_before_the_statement_is_validated(self):
        periode = self.demarrer(NOV)
        attendu = periodes.SANS_RELEVE.format(mois="de novembre 2026")

        def refuse():
            self.assertEqual(message(lambda: periodes.soumettre(periode, self.agent_rem)), attendu)
            self.assertIsNone(self.lire(periode).cloture)

        refuse()
        # The other writes of the month do not wait.
        periodes.verser_scolarite(periode, self.agent_rem)
        self.assertEqual(periodes.verifier_modifiable(periode), periode)
        releve = soumettre_releve(NOV, self.attache)
        refuse()
        services.rejeter(releve.operation, self.chef_bureau, MOTIF)
        refuse()
        self.transmettre()
        self.assertEqual(self.clore(periode).etat, E.CLOTUREE)

    def test_each_step_of_the_circuit_checks_it(self):
        periode = self.en_cours()
        operation = periodes.soumettre(periode, self.agent_rem).operation
        attendu = periodes.SANS_RELEVE.format(mois="de novembre 2026")
        with patch.object(periodes, "mois_transmis", return_value=set()):
            self.assertEqual(message(lambda: services.valider(operation, self.chef_rem)), attendu)
        services.valider(operation, self.chef_rem)
        with patch.object(periodes, "mois_transmis", return_value=set()):
            self.assertEqual(message(lambda: services.valider(operation, self.directeur)), attendu)

    def test_a_month_before_the_first_statement_does_not_wait(self):
        self.transmettre(DEC)
        novembre = self.demarrer(NOV)
        self.assertEqual(self.clore(novembre).etat, E.CLOTUREE)
        janvier_attend = periodes.SANS_RELEVE.format(mois="de janvier 2027")
        self.clore(self.demarrer(DEC))
        janvier = self.demarrer(JAN)
        self.assertEqual(
            message(lambda: periodes.soumettre(janvier, self.agent_rem)), janvier_attend
        )


class SchoolBonusMonthTests(PaieHierarchie):
    """Family allowances B7, B8."""

    def verser(self, periode):
        return periodes.verser_scolarite(periode, self.agent_rem)

    def retirer(self, periode):
        return periodes.retirer_scolarite(periode, self.agent_rem)

    def test_one_month_a_year(self):
        novembre = self.en_cours(NOV)
        self.verser(novembre)
        self.assertEqual(message(lambda: self.verser(novembre)), periodes.SCOLARITE_DEJA)
        self.clore(novembre)
        decembre = self.en_cours(DEC)
        self.assertEqual(
            message(lambda: self.verser(decembre)),
            "La prime de scolarité de 2026 est déjà versée avec la paie de novembre 2026.",
        )
        self.clore(decembre)
        self.verser(self.en_cours(JAN))
        self.assertEqual(
            list(VersementScolarite.objects.values_list("annee", "periode__mois")),
            [(2027, JAN), (2026, NOV)],
        )

    def test_taken_off_then_set_on_another_month(self):
        novembre = self.en_cours(NOV)
        self.assertEqual(message(lambda: self.retirer(novembre)), periodes.SCOLARITE_ABSENTE)
        self.verser(novembre)
        self.retirer(novembre)
        self.clore(novembre)
        self.verser(self.en_cours(DEC))
        self.assertEqual(VersementScolarite.objects.get().periode.mois, DEC)
        entrees = EntreeAudit.objects.filter(objet_libelle__startswith="Prime de scolarité")
        self.assertEqual(
            list(entrees.order_by("pk").values_list("action", "objet_libelle", "auteur")),
            [
                ("creation", "Prime de scolarité 2026, paie 11/2026", self.agent_rem.pk),
                ("suppression", "Prime de scolarité 2026, paie 11/2026", self.agent_rem.pk),
                ("creation", "Prime de scolarité 2026, paie 12/2026", self.agent_rem.pk),
            ],
        )

    def test_locked_with_the_month(self):
        novembre = periodes.ouvrir(NOV, self.agent_rem)
        self.assertEqual(message(lambda: self.verser(novembre)), periodes.NON_DEMARREE)
        periodes.demarrer(novembre, self.agent_rem)
        self.verser(novembre)
        self.transmettre()
        operation = periodes.soumettre(novembre, self.agent_rem).operation
        for faire in (self.verser, self.retirer):
            self.assertEqual(message(lambda faire=faire: faire(novembre)), periodes.EN_CIRCUIT)
        services.rejeter(operation, self.chef_rem, MOTIF)
        self.retirer(novembre)
        self.verser(novembre)
        self.clore(novembre)
        for faire in (self.verser, self.retirer):
            self.assertEqual(message(lambda faire=faire: faire(novembre)), PERIODE_CLOTUREE)
        versement = VersementScolarite.objects.get()
        with self.assertRaises(PermissionError):
            versement.delete()
        with self.assertRaises(PermissionError):
            versement.save()
        with self.assertRaises(PermissionError):
            VersementScolarite.objects.create(periode=self.lire(novembre))


class ConcurrentSchoolBonusTests(TransactionTestCase):
    """Family allowances P3: one of two requests at the same time is refused."""

    def test_one_of_two_is_refused(self):
        auteur = get_user_model().objects.create_user("remuneration", password="x")
        periode = periodes.demarrer(periodes.ouvrir(NOV, auteur), auteur)
        depart = Barrier(2, timeout=10)
        resultats = []

        def verser():
            try:
                depart.wait()
                periodes.verser_scolarite(periode, auteur)
                resultats.append("versée")
            except ValidationError as error:
                resultats.append(error.messages[0])
            finally:
                connection.close()

        fils = [Thread(target=verser) for _ in range(2)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=20)
        self.assertCountEqual(resultats, ["versée", periodes.SCOLARITE_DEJA])
        self.assertEqual(VersementScolarite.objects.count(), 1)


class ConcurrentSubmissionTests(TransactionTestCase):
    """B7: of two submissions at the same time, one is refused."""

    def test_one_of_two_is_refused(self):
        auteur = get_user_model().objects.create_user("remuneration", password="x")
        # This kind of test runs on an emptied database: the days saved with the figures.
        Parametre.objects.get_or_create(
            cle=Cle.JOURS_BASE_PAIE, defaults={"valeur": 26, "date_ouverture": date(2015, 1, 1)}
        )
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

        with (
            patch.object(periodes.services, "soumettre", circuit),
            patch.object(periodes, "sans_releve", return_value=""),
            patch("apps.paie.calcul_mois.calculer", return_value=[]),
        ):
            fils = [Thread(target=soumettre) for _ in range(2)]
            for fil in fils:
                fil.start()
            for fil in fils:
                fil.join(timeout=20)
        self.assertCountEqual(resultats, ["soumise", periodes.EN_CIRCUIT])
        self.assertEqual(CloturePaie.objects.count(), 1)


class ApiTests(PaieHierarchie):
    """D10 to D13, P1 to P5."""

    URL = "/api/paie/periodes/"

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def compte(self, groupe):
        user = get_user_model().objects.create_user(f"u-{groupe}", password="x")
        user.groups.set(Group.objects.filter(name=groupe))
        return user

    def post(self, user, suite="", corps=None):
        return self.api(user).post(f"{self.URL}{suite}", corps or {}, format="json")

    def test_from_opening_to_closing(self):
        self.transmettre()
        response = self.post(self.agent_rem, corps={"mois": "2026-11"})
        self.assertEqual(response.status_code, 201, response.content)
        corps = response.json()
        self.assertEqual(
            (corps["mois"], corps["etat"], corps["cloture"], corps["decisions"]),
            ("2026-11", "ouverte", None, []),
        )
        self.assertEqual(corps["blocage_cloture"], periodes.NON_DEMARREE)
        pk = corps["id"]
        corps = self.post(self.agent_rem, f"{pk}/demarrer/").json()
        self.assertEqual((corps["etat"], corps["demarree_par"]), ("en_cours", "agent_rem"))
        self.assertEqual(corps["blocage_cloture"], "")
        corps = self.post(self.agent_rem, f"{pk}/soumettre/").json()
        self.assertEqual(corps["cloture"]["statut"], "soumise")
        self.assertEqual(corps["blocage_cloture"], periodes.EN_CIRCUIT)

        boite = self.api(self.chef_rem).get("/api/validations/?boite=a_valider").json()
        self.assertEqual(
            [(o["type_operation"], o["mois"], o["agent"]) for o in boite],
            [("cloture_paie", "2026-11", None)],
        )
        operation = f"/api/validations/{boite[0]['id']}/"
        rejet = self.api(self.chef_rem).post(f"{operation}rejeter/", {"motif": MOTIF})
        self.assertEqual(rejet.status_code, 200)
        mienne = self.api(self.agent_rem).get("/api/validations/?boite=mes_saisies").json()[0]
        self.assertFalse(mienne["peut_soumettre"])

        self.post(self.agent_rem, f"{pk}/soumettre/")
        derniere = Operation.objects.latest("pk").pk
        for user in (self.chef_rem, self.directeur):
            response = self.api(user).post(f"/api/validations/{derniere}/valider/")
            self.assertEqual(response.status_code, 200, response.content)
        corps = self.api(self.directeur).get(f"{self.URL}{pk}/").json()
        self.assertEqual(corps["etat"], "cloturee")
        self.assertIsNotNone(corps["cloturee_le"])
        self.assertEqual(
            [(d["resultat"], d["auteur"]) for d in corps["decisions"]],
            [
                ("soumise", "agent_rem"),
                ("rejetee", "chef_rem"),
                ("soumise", "agent_rem"),
                ("validee", "chef_rem"),
                ("approuvee", "directeur"),
            ],
        )
        self.assertEqual(corps["decisions"][1]["motif"], MOTIF)

    def test_the_refusals(self):
        for mois in ("", "2026-13", "novembre"):
            self.assertIn("mois", self.post(self.agent_rem, corps={"mois": mois}).json())
        self.assertEqual(self.post(self.agent_rem).json(), {"mois": ["Indiquez le mois."]})
        periode = self.en_cours()
        response = self.post(self.agent_rem, corps={"mois": "2026-11"})
        self.assertEqual((response.status_code, response.json()), (400, {"mois": [PERIODE_EXISTE]}))
        response = self.post(self.agent_rem, f"{periode.pk}/demarrer/")
        self.assertEqual(response.json(), {"non_field_errors": [periodes.DEJA_DEMARREE]})
        sans_agent = self.compte("Rémunération")
        response = self.post(sans_agent, f"{periode.pk}/soumettre/")
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(self.lire(periode).cloture)  # the whole submission is undone

    def test_the_month_of_the_school_bonus(self):
        periode = self.en_cours()
        url = f"{self.URL}{periode.pk}/scolarite/"
        lire = self.api(self.directeur)
        self.assertFalse(lire.get(self.URL).json()[0]["prime_scolarite"])
        for user in (self.agent_rem, self.chef_rem):
            response = self.api(user).post(url)
            self.assertEqual(
                (response.status_code, response.json()["prime_scolarite"]), (200, True)
            )
            self.assertTrue(lire.get(self.URL).json()[0]["prime_scolarite"])
            response = self.api(user).post(url)
            self.assertEqual(response.json(), {"non_field_errors": [periodes.SCOLARITE_DEJA]})
            response = self.api(user).delete(url)
            self.assertEqual(
                (response.status_code, response.json()["prime_scolarite"]), (200, False)
            )
        self.assertEqual(self.api(self.agent_rem).get(url).status_code, 405)
        for groupe in ("Direction RH", "Administrateur système", "Auditeur", "Social",
                       "Gestion de carrière"):  # fmt: skip
            client = self.api(self.compte(groupe))
            for methode in ("post", "delete"):
                self.assertEqual(getattr(client, methode)(url).status_code, 403, groupe)
        self.assertEqual(self.api().post(url).status_code, 401)

    def test_the_list_says_what_blocks_each_month(self):
        self.en_cours(NOV)
        periodes.ouvrir(DEC, self.agent_rem)
        decembre, novembre = self.api(self.directeur).get(self.URL).json()
        self.assertIn("de novembre 2026", decembre["blocage_demarrage"])
        self.assertEqual(novembre["blocage_demarrage"], periodes.DEJA_DEMARREE)
        self.assertNotIn("decisions", novembre)

    def test_the_missing_statement_is_told(self):
        """Variable items S3."""
        periode = periodes.ouvrir(NOV, self.agent_rem)

        def lire():
            corps = self.api(self.agent_rem).get(self.URL).json()[0]
            return corps["blocage_cloture"], corps["releve_manquant"]

        self.assertEqual(lire(), (periodes.NON_DEMARREE, False))
        periodes.demarrer(periode, self.agent_rem)
        self.assertEqual(lire(), (periodes.SANS_RELEVE.format(mois="de novembre 2026"), True))
        response = self.post(self.agent_rem, f"{periode.pk}/soumettre/")
        self.assertEqual(
            (response.status_code, response.json()["non_field_errors"]), (400, [lire()[0]])
        )
        self.transmettre()
        self.assertEqual(lire(), ("", False))

    def test_the_list_takes_no_query_per_month(self):
        client = self.api(self.directeur)
        self.clore(self.en_cours(NOV))
        client.get(self.URL)
        with CaptureQueriesContext(connection) as une:
            client.get(self.URL)
        self.clore(self.en_cours(DEC))
        with CaptureQueriesContext(connection) as deux:
            client.get(self.URL)
        self.assertEqual(len(une), len(deux))

    def test_who_reads_and_writes(self):
        periode = self.en_cours()
        detail = f"{periode.pk}/"
        for groupe in ("Direction RH", "Administrateur système", "Auditeur", "Social",
                       "Gestion de carrière"):  # fmt: skip
            user = self.compte(groupe)
            lecture = 200 if groupe == "Direction RH" else 403
            for url in (self.URL, f"{self.URL}{detail}"):
                self.assertEqual(self.api(user).get(url).status_code, lecture, groupe)
            for suite in ("", f"{detail}demarrer/", f"{detail}soumettre/"):
                response = self.post(user, suite, {"mois": "2026-12"})
                self.assertEqual(response.status_code, 403, (groupe, suite))
        self.assertEqual(self.api().get(self.URL).status_code, 401)
        self.assertEqual(self.post(None, f"{detail}soumettre/").status_code, 401)
        self.assertEqual(self.post(self.chef_rem, corps={"mois": "2026-12"}).status_code, 201)
        for methode in ("patch", "delete"):
            response = getattr(self.api(self.agent_rem), methode)(f"{self.URL}{detail}")
            self.assertIn(response.status_code, (403, 405))

    def test_the_operation_gives_the_month_only(self):
        operation = periodes.soumettre(self.en_cours(), self.agent_rem).operation
        lecteur = self.api(self.attache)  # Gestion de carrière, without Paie
        corps = lecteur.get(f"/api/validations/{operation.pk}/").json()
        self.assertEqual(corps["mois"], "2026-11")
        self.assertFalse([cle for cle in corps if "paie" in cle or "cloture" in cle])

    def test_each_step_is_audited_with_its_author(self):
        periode = self.en_cours()
        cloture = periodes.soumettre(periode, self.agent_rem)
        entrees = EntreeAudit.objects.filter(module="paie", auteur=self.agent_rem)
        self.assertEqual(
            list(entrees.order_by("pk").values_list("action", "objet_libelle")),
            [
                ("creation", "Paie 11/2026"),
                ("modification", "Paie 11/2026"),
                ("creation", str(cloture)),
            ],
        )

    def test_the_admin_pages_only_read(self):
        periode = self.clore(self.en_cours())
        admin = get_user_model().objects.create_superuser("root", password="x")
        self.client.force_login(admin)
        base = "/admin/paie/periodepaie/"
        pages = {"": 200, f"{periode.pk}/change/": 200, "add/": 403, f"{periode.pk}/delete/": 403}
        for page, attendu in pages.items():
            self.assertEqual(self.client.get(base + page).status_code, attendu, page)


@override_settings(DEBUG=True)
class DemoTests(TestCase):
    """Validation 4.3: the demo months, twice."""

    def test_refused_without_debug_or_linked_accounts(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("create_demo_periodes", stdout=StringIO())
        with self.assertRaisesMessage(CommandError, "demo.chef-remuneration"):
            call_command("create_demo_periodes", stdout=StringIO())

    def test_two_closed_months_and_one_in_progress(self):
        call_command("create_demo_users", password="demo-test", stdout=StringIO())
        call_command("create_demo_agents", stdout=StringIO())
        out = StringIO()
        call_command("create_demo_periodes", stdout=out)
        self.assertIn("3 créés", out.getvalue())
        mois = [p.etat for p in PeriodePaie.objects.all()]
        self.assertEqual(mois, [E.EN_COURS, E.CLOTUREE, E.CLOTUREE])
        premier = PeriodePaie.objects.first().mois
        self.assertEqual(premier, timezone.localdate().replace(day=1))
        # Payroll run plan 4.1: the closed months have their figures, and the CNSS of both is
        # caught up for the agent affiliated this month.
        closes = [p for p in PeriodePaie.objects.all() if p.etat == E.CLOTUREE]
        self.assertTrue(all(p.cloture.fait_foi and p.cloture.net for p in closes))
        rattrapes = {p.agent.matricule[6:10]: len(p.rattrapages) for p in calculer(premier)}
        self.assertEqual({m: n for m, n in rattrapes.items() if n}, {"0021": 2})
        call_command("create_demo_periodes", stdout=out)
        self.assertIn("0 créés", out.getvalue())
        self.assertEqual(PeriodePaie.objects.count(), 3)
        # The agents again, one of whom has had their hiring date corrected.
        call_command("create_demo_agents", stdout=out)
        self.assertIn("0 contrats créés", out.getvalue())
        # Control report plan 4.1: a hiring date corrected by hand, to justify.
        rapport = controle.lire(PeriodePaie.objects.first()).rapport
        anomalies = [
            (li["matricule"], c["code"]) for li in rapport["agents"] for c in li["causes"]
            if c["anomalie"]
        ]  # fmt: skip
        self.assertEqual(anomalies, [("ARPTC/0013/2019", "rappel")])
        # Retroactive adjustments plan 4.1: a promotion decided late, and that hiring date.
        rappels = {
            p.agent.matricule: [(r.mois, c.detail) for r in p.rappels for c in r.constats]
            for p in PaieDuMois.calculer(premier).lignes
            if p.rappels
        }
        dernier = closes[0].mois
        self.assertEqual(
            rappels["ARPTC/0007/2015"],
            [(dernier, f"Grade AEP → AGM, promotion au {dernier:%d/%m/%Y}")],
        )
        self.assertEqual(
            [m for m, _ in rappels["ARPTC/0013/2019"]], [closes[1].mois, closes[0].mois]
        )
        self.assertEqual(set(rappels), {"ARPTC/0007/2015", "ARPTC/0013/2019"})
        # Payslip plan 4.1: their header, once.
        self.assertEqual(EnTeteBulletin.objects.get().date_effet, closes[-1].mois)
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("create_demo_en_tete", stdout=StringIO())
