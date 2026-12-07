"""Annual leave through the API. See specs/2026-12-07-annual-leave (D10, D13, D14;
validation A5)."""

from datetime import date

from apps.audit.models import EntreeAudit
from apps.validations import services
from apps.validations.models import Operation, TypeOperation

from . import conges
from .models import SoldeConge
from .test_absence_api import READERS
from .test_absence_api import Base as AbsenceApiBase
from .test_access import member


class Base(AbsenceApiBase):
    def conges(self, user=None, **params):
        return self.api(user or self.personnel).get(f"/api/agents/{self.sujet.pk}/conges/", params)

    def solde(self, user=None, method="post", **data):
        values = {"annee": 2025, "jours": "4.5", "motif": "Registre papier", **data}
        client = self.api(user or self.personnel)
        return getattr(client, method)(f"/api/agents/{self.sujet.pk}/solde-conge/", values,
                                       format="json")  # fmt: skip


class CongesApiTests(Base):
    def test_a_year_with_its_terms(self):
        response = self.conges(annee=2025)
        self.assertEqual(response.status_code, 200, response.json())
        data = response.json()
        self.assertEqual(data["annee"], 2025)
        self.assertEqual(data["premiere_annee"], 2015)
        conge = data["conge"]
        self.assertEqual((conge["droit"], conge["acquis"], conge["report"]), (14, 14, 14.0))
        self.assertIsNone(data["solde_initial"])

    def test_a_year_before_the_history_has_no_leave(self):
        self.assertIsNone(self.conges(annee=2010).json()["conge"])

    def test_a_wrong_year_is_refused_in_french(self):
        response = self.conges(annee="deux")
        self.assertEqual(response.status_code, 400)
        self.assertIn("2000", response.json()["annee"][0])

    def test_every_agent_reader_reads(self):
        for groupe in READERS:
            with self.subTest(groupe):
                self.assertEqual(self.conges(member(f"l-{groupe}", groupe)).status_code, 200)
        self.assertEqual(self.conges(member("personne")).status_code, 403)


class SoldeCongeApiTests(Base):
    """A5: the opening balance, through the circuit, audited, one per agent."""

    def test_recorded_as_a_draft_then_validated_and_counted(self):
        response = self.solde()
        self.assertEqual(response.status_code, 201, response.json())
        data = response.json()
        self.assertEqual((data["jours"], data["operation"]["statut"]), (4.5, "brouillon"))
        self.assertEqual(self.conges(annee=2025).json()["conge"]["report"], 14.0)  # not yet
        operation = Operation.objects.get(pk=data["operation"]["id"])
        self.assertEqual(operation.type_operation, TypeOperation.SOLDE_CONGE)
        services.soumettre(operation, self.personnel)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, "validee")
        conge = self.conges(annee=2025).json()["conge"]
        self.assertEqual((conge["report"], conge["report_initial"]), (4.5, True))
        entry = EntreeAudit.objects.get(table__model="soldeconge", action="creation")
        self.assertEqual(entry.auteur, self.personnel)

    def test_corrected_while_a_draft_not_once_submitted(self):
        operation = Operation.objects.get(pk=self.solde().json()["operation"]["id"])
        response = self.solde(method="patch", jours="6")
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["jours"], 6.0)
        services.soumettre(operation, self.personnel)
        response = self.solde(method="patch", jours="7")
        self.assertEqual(response.status_code, 400)
        self.assertIn("en cours de validation", response.json()["non_field_errors"][0])

    def test_one_per_agent_and_errors_on_their_fields(self):
        self.solde()
        response = self.solde(annee=2024)
        self.assertEqual(response.status_code, 400)
        self.assertIn("agent", response.json())
        self.assertEqual(SoldeConge.objects.count(), 1)
        self.assertIn("jours", self.solde(method="patch", jours="1.3").json())
        self.assertIn("motif", self.solde(method="patch", motif="").json())

    def test_others_cannot_record_and_nothing_is_deleted(self):
        for groupe in READERS:
            with self.subTest(groupe):
                response = self.solde(member(f"w-{groupe}", groupe))
                self.assertEqual(response.status_code, 403)
        self.solde()
        response = self.api(self.personnel).delete(f"/api/agents/{self.sujet.pk}/solde-conge/")
        self.assertEqual(response.status_code, 405)


class AuDelaTests(Base):
    """A4: a leave beyond the balance needs the Direction RH, whatever the rule."""

    def poser(self, debut, fin):
        response = self.creer(type=self.conge.pk, date_debut=debut, date_fin=fin)
        self.assertEqual(response.status_code, 201, response.json())
        return Operation.objects.get(pk=response.json()["operation"]["id"])

    def soumettre(self, operation):
        return services.soumettre(operation, self.personnel)

    def test_within_the_balance_stops_at_the_superior(self):
        operation = self.soumettre(self.poser("2025-03-10", "2025-03-14"))
        self.assertEqual((operation.approbation_requise, operation.motif_approbation), (False, ""))
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, "validee")

    def test_beyond_the_balance_goes_on_to_the_direction_rh(self):
        attendu = conges.apercu(conges.agent_pour_conges(self.sujet.pk), date(2025, 3, 3),
                                date(2025, 5, 30))  # fmt: skip
        self.assertGreater(attendu.au_dela, 0)
        operation = self.soumettre(self.poser("2025-03-03", "2025-05-30"))
        self.assertTrue(operation.approbation_requise)
        self.assertEqual(operation.motif_approbation,
                         f"Au-delà du solde : {int(attendu.au_dela)} jours.")  # fmt: skip
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, "a_approuver")
        services.valider(operation, self.directeur)
        operation.refresh_from_db()
        self.assertEqual(operation.statut, "validee")

    def test_the_other_leave_counts_and_the_decision_is_kept(self):
        services.valider(self.soumettre(self.poser("2025-03-03", "2025-03-14")), self.chef_bureau)
        # On 2 June: 14 carried + 5 earned - 10 taken = 9 left, for 10 days.
        operation = self.soumettre(self.poser("2025-06-02", "2025-06-13"))
        self.assertEqual(operation.motif_approbation, "Au-delà du solde : 1 jour.")
        SoldeConge.objects.create(agent=self.sujet, annee=2025, jours=30, motif="Registre")
        operation.refresh_from_db()
        self.assertTrue(operation.approbation_requise)

    def test_the_opening_balance_changes_the_result(self):
        SoldeConge.objects.create(agent=self.sujet, annee=2025, jours=80, motif="Registre")
        operation = self.soumettre(self.poser("2025-03-03", "2025-05-30"))
        self.assertFalse(operation.approbation_requise)

    def test_other_types_never_ask(self):
        response = self.creer(type=self.circ.pk, date_debut="2025-03-10", date_fin="2025-03-12")
        operation = Operation.objects.get(pk=response.json()["operation"]["id"])
        self.assertFalse(self.soumettre(operation).approbation_requise)

    def test_the_preview_gives_days_and_balance_after(self):
        url = f"/api/agents/{self.sujet.pk}/conges/apercu/"
        data = (
            self.api(self.personnel).get(url, {"debut": "2025-03-10", "fin": "2025-03-14"}).json()
        )
        self.assertEqual(data["jours"], 5)
        self.assertEqual(data["solde_apres"], data["solde"] - 5)
        self.assertEqual(data["au_dela"], 0)
        response = self.api(self.personnel).get(url, {"debut": "2025-03-14", "fin": "2025-03-10"})
        self.assertEqual(response.status_code, 400)
