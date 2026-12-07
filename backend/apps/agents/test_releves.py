"""Days of absence for pay: the statement. See specs/2026-12-07-absence-days-pay (validation A2,
A4)."""

from datetime import date, timedelta
from unittest import mock

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import EntreeAudit
from apps.referentiels.models import JourFerie
from apps.validations import services
from apps.validations.models import Operation, TypeOperation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from . import absences, releves
from .jours_paie import mois_suivant
from .models import LigneReleve, ReleveAbsences
from .test_access import member
from .test_jours_paie import MARS
from .test_jours_paie import Base as JoursBase

URL = "/api/agents/absences/paie/"
AVRIL, MAI, JUIN = date(2025, 4, 1), date(2025, 5, 1), date(2025, 6, 1)
PREPARENT = ("Administration du personnel", "Chef de service — Administration du personnel")
LISENT = (*PREPARENT, "Rémunération", "Chef de service — Rémunération", "Direction RH")


class Base(JoursBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.chef = cls.personne("chef_perso", cls.scar, cls.f_cs, PREPARENT[1])

    def transmettre(self, mois, auteur=None) -> ReleveAbsences:
        """Submitted and validated."""
        releve = releves.soumettre(mois, auteur or self.personnel)
        services.valider(releve.operation, self.chef_bureau)
        return releve

    def page(self, mois, user=None, **params) -> dict:
        response = self.api(user or self.personnel).get(URL, {"mois": f"{mois:%Y-%m}", **params})
        self.assertEqual(response.status_code, 200, response.json())
        return response.json()

    def lignes(self, releve) -> list[tuple]:
        return list(releve.lignes.values_list("agent_id", "mois", "effet_paie", "jours"))

    def refuse(self, mois, message):
        with self.assertRaises(ValidationError) as ctx:
            releves.soumettre(mois, self.personnel)
        self.assertEqual(ctx.exception.messages, [message])


class CircuitTests(Base):
    def test_frozen_at_submission_and_validated_by_the_superior(self):
        row = self.injustifier(date(2025, 3, 10), date(2025, 3, 14))
        releve = releves.soumettre(MARS, self.personnel)
        self.assertEqual((releve.operation.statut, releve.operation.agent), (S.SOUMISE, None))
        absences.annuler(row, "Erreur de saisie", self.personnel)
        with self.assertRaises(PermissionDenied):
            services.valider(releve.operation, self.personnel)
        services.valider(releve.operation, self.chef_bureau)
        page = self.page(MARS)
        self.assertTrue(page["fige"])
        self.assertEqual(page["releve"]["statut"], "validee")
        jours = {"non_remuneree": 5, "retenue_salaire": 0, "transport_retenu": 0}
        self.assertEqual(page["lignes"][0]["jours"], jours)
        self.assertEqual(page["lignes"][0]["unite_nom"], "Unité BCAR")

    def test_the_chef_s_own_statement_goes_to_their_superior(self):
        operation = releves.soumettre(MARS, self.chef).operation
        self.assertFalse(services.peut_decider(operation, self.chef))
        self.assertTrue(services.peut_decider(operation, self.directeur))

    def test_rejected_then_submitted_again_by_another_with_fresh_figures(self):
        releve = releves.soumettre(MARS, self.personnel)
        services.rejeter(releve.operation, self.chef_bureau, "Il manque une absence.")
        self.injustifier(date(2025, 3, 10))
        page = self.page(MARS)
        self.assertEqual((page["fige"], page["releve"]["motif_rejet"], len(page["lignes"])),
                         (False, "Il manque une absence.", 1))  # fmt: skip
        with self.assertRaisesMessage(ValidationError, releves.REJETE):
            services.soumettre(releve.operation, self.personnel)
        mes = self.api(self.personnel).get("/api/validations/", {"boite": "mes_saisies"}).json()
        self.assertEqual([(o["mois"], o["agent"], o["peut_soumettre"]) for o in mes],
                         [("2025-03", None, False)])  # fmt: skip
        second = releves.soumettre(MARS, self.chef)
        self.assertEqual(self.lignes(second), [(self.lui.pk, MARS, "non_remuneree", 1)])
        releve.refresh_from_db()
        self.assertEqual((releve.remplace, releve.operation.statut), (True, S.REJETEE))

    def test_no_gap_no_future_no_second(self):
        suivant = mois_suivant(timezone.localdate().replace(day=1))
        self.refuse(suivant, releves.MOIS_FUTUR)
        releve = releves.soumettre(AVRIL, self.personnel)
        self.refuse(AVRIL, "Le relevé d'avril 2025 attend sa validation.")
        self.refuse(MAI, "Le relevé d'avril 2025 attend sa validation.")
        services.valider(releve.operation, self.chef_bureau)
        self.refuse(AVRIL, releves.DEJA_VALIDE)
        self.refuse(MARS, releves.AVANT_PREMIER)
        self.refuse(JUIN, "Le prochain relevé à soumettre est celui de mai 2025.")
        self.assertEqual(self.lignes(self.transmettre(MAI)), [])  # an empty month

    def test_a_rejected_first_statement_leaves_the_choice_of_the_month(self):
        releve = releves.soumettre(AVRIL, self.personnel)
        services.rejeter(releve.operation, self.chef_bureau, "Mauvais mois choisi.")
        self.transmettre(MARS)
        self.transmettre(AVRIL)

    def test_the_current_month_before_its_end(self):
        releves.soumettre(timezone.localdate().replace(day=1), self.personnel)

    def test_the_database_refuses_a_second_statement_and_a_wrong_operation(self):
        releves.soumettre(MARS, self.personnel)
        operation = Operation.objects.create(
            type_operation=TypeOperation.RELEVE_ABSENCES, auteur=self.personnel
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReleveAbsences.objects.create(mois=MARS, operation=operation)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Operation.objects.create(type_operation=TypeOperation.ABSENCE, auteur=self.personnel)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Operation.objects.create(type_operation=TypeOperation.RELEVE_ABSENCES, agent=self.lui)

    def test_nothing_kept_when_the_author_has_no_superior(self):
        with mock.patch("apps.validations.circuit.validateurs", return_value=[]):
            with self.assertRaises(ValidationError):
                releves.soumettre(MARS, self.personnel)
        self.assertFalse(ReleveAbsences.objects.exists())

    def test_frozen_audited_and_never_deleted(self):
        self.injustifier(date(2025, 3, 10))
        releve = releves.soumettre(MARS, self.personnel)
        ligne = releve.lignes.get()
        for row in (releve, ligne):
            with self.assertRaises(PermissionError):
                row.save()
            with self.assertRaises(PermissionError):
                row.delete()
            entree = EntreeAudit.objects.get(table__model=row._meta.model_name, objet_id=row.pk)
            self.assertEqual((entree.auteur, entree.module), (self.personnel, "agents"))


class CorrectionTests(Base):
    def test_late_shortened_and_cancelled_once_only(self):
        longue = self.injustifier(date(2025, 3, 10), date(2025, 3, 14))
        annulee = self.absenter(self.maladie, date(2025, 3, 17), date(2025, 3, 18), agent=self.elle)
        attente = self.injustifier(date(2025, 3, 24), statut=S.SOUMISE)
        self.assertEqual([a["id"] for a in self.page(MARS)["en_attente"]], [attente.pk])
        self.transmettre(MARS)
        absences.raccourcir(longue, date(2025, 3, 11), self.personnel)  # -3
        absences.annuler(annulee, "Erreur de saisie", self.personnel)  # -2
        services.valider(attente.operation, self.chef_bureau)  # +1
        self.injustifier(date(2025, 4, 2))
        self.assertEqual(
            [(c["agent"], c["mois"], c["jours"]["non_remuneree"], c["jours"]["retenue_salaire"])
             for c in self.page(AVRIL)["corrections"]],
            [(self.elle.pk, "2025-03", 0, -2), (self.lui.pk, "2025-03", -2, 0)],
        )  # fmt: skip
        avril = self.transmettre(AVRIL)
        self.assertCountEqual(self.lignes(avril), [
            (self.lui.pk, AVRIL, "non_remuneree", 1),
            (self.lui.pk, MARS, "non_remuneree", -2),
            (self.elle.pk, MARS, "retenue_salaire", -2),
        ])  # fmt: skip
        self.assertEqual(self.lignes(self.transmettre(MAI)), [])
        absences.annuler(attente, "Erreur de saisie", self.personnel)
        self.assertEqual(self.lignes(releves.soumettre(JUIN, self.personnel)),
                         [(self.lui.pk, MARS, "non_remuneree", -1)])  # fmt: skip

    def test_a_rejected_statement_gave_nothing(self):
        self.transmettre(MARS)
        self.injustifier(date(2025, 3, 10))
        releve = releves.soumettre(AVRIL, self.personnel)
        services.rejeter(releve.operation, self.chef_bureau, "À revoir ensemble.")
        self.assertEqual(self.lignes(releves.soumettre(AVRIL, self.personnel)),
                         [(self.lui.pk, MARS, "non_remuneree", 1)])  # fmt: skip

    def test_months_before_the_first_statement_never_corrected(self):
        self.transmettre(AVRIL)
        self.injustifier(date(2025, 3, 10))
        self.assertEqual(self.lignes(self.transmettre(MAI)), [])
        self.assertEqual(len(self.page(MARS)["lignes"]), 1)

    def test_a_holiday_added_late(self):
        self.injustifier(date(2025, 3, 10), date(2025, 3, 14))
        self.transmettre(MARS)
        JourFerie.objects.create(nom="Deuil", jour=12, mois=3, annee=2025, date_ouverture=D2015)
        self.assertEqual(self.lignes(self.transmettre(AVRIL)),
                         [(self.lui.pk, MARS, "non_remuneree", -1)])  # fmt: skip


class AccesTests(Base):
    """A4."""

    def test_readers_and_preparers(self):
        self.absenter(self.maternite, date(2025, 3, 10), None, agent=self.elle)
        for groupe in (*LISENT, "Gestion de carrière", "Social", "Formation", "Auditeur"):
            with self.subTest(groupe=groupe):
                api = self.api(member(groupe, groupe))
                lecture = api.get(URL, {"mois": "2025-03"})
                self.assertEqual(lecture.status_code, 200 if groupe in LISENT else 403)
                # A preparer without an agent is refused by the circuit, not by the profile.
                envoi = api.post(f"{URL}soumettre/", {"mois": "2025-03"}, format="json")
                self.assertEqual(envoi.status_code, 400 if groupe in PREPARENT else 403)
        self.assertEqual(self.api(self.personnel).get(URL, {"mois": "x"}).status_code, 400)
        self.assertEqual(self.api(self.personnel).get(URL, {"mois": "2010-01"}).status_code, 400)

    def test_submitted_through_the_api_for_every_service(self):
        self.injustifier(date(2025, 3, 10))
        self.assertEqual(len(self.page(MARS, unite=self.scar.pk)["lignes"]), 1)
        self.assertEqual(self.page(MARS, unite=self.baut.pk)["lignes"], [])
        response = self.api(self.personnel).post(f"{URL}soumettre/", {"mois": "2025-03"},
                                                 format="json")  # fmt: skip
        self.assertEqual(response.status_code, 201, response.json())
        self.assertFalse(response.json()["peut_soumettre"])
        self.assertEqual(LigneReleve.objects.count(), 1)
        a_valider = self.api(self.chef_bureau).get("/api/validations/").json()
        self.assertEqual([(o["type_libelle"], o["mois"], o["agent"]) for o in a_valider],
                         [("Relevé des absences", "2025-03", None)])  # fmt: skip
        self.assertEqual(self.page(MARS, unite=self.baut.pk)["lignes"], [])

    def test_no_reason_birth_date_or_piece(self):
        debut = date(2025, 3, 10)
        self.absenter(self.maternite, debut, None, agent=self.elle,
                      naissance_prevue=debut + timedelta(days=20))  # fmt: skip
        self.injustifier(date(2025, 3, 24), statut=S.SOUMISE)
        texte = self.api(self.personnel).get(URL, {"mois": "2025-03"}).content.decode()
        for interdit in ("Repos", "naissance", "2025-03-30", "piece", '"motif"'):
            self.assertNotIn(interdit, texte)
