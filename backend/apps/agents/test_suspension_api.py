"""Suspensions under the workflow and through the API. See specs/2026-12-01-suspensions
(D11, D12, D18, D19)."""

from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, Parametre, PieceRequise
from apps.validations import services
from apps.validations.models import RegleApprobation, TypeOperation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015

from .carriere_views import PAS_UNE_SUSPENSION, SUSPENSION_EN_VALIDATION
from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import RENOUVELLEMENT_LIMITE, Agent, PieceJointe, Reprise, Suspension
from .pieces import etat_pieces
from .serializers import etat_json
from .test_access import member
from .test_suspensions import Base as RecordBase
from .validation import ouvrir_operation


class Base(RecordBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        PieceRequise.objects.create(evenement="reprise", type_document=cls.dec,
                                    obligatoire=True, date_ouverture=D2015)  # fmt: skip

    pieces = 0

    def decision(self, row):
        Base.pieces += 1
        content = b"%PDF-1.4 decision suspension " + str(Base.pieces).encode()
        document = create_document(row.agent, self.dec, SimpleUploadedFile("dec.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()

    def entrer(self, row, auteur=None):
        auteur = auteur or self.attache
        row.cree_par = row.modifie_par = auteur
        row.full_clean()
        row.save()
        return ouvrir_operation(row, auteur)

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, quoi="suspensions", agent=None, pk=None):
        base = f"/api/agents/{(agent or self.juriste.agent).pk}/{quoi}/"
        return f"{base}{pk}/" if pk else base

    def nouvelle(self, **extra):
        data = {"type_suspension": self.dispo.pk, "date_debut": "2024-01-01",
                "date_fin": "2025-12-31", "reference_decision": "DEC/S/4",
                "date_decision": "2023-12-15", **extra}  # fmt: skip
        return self.api(self.attache).post(self.url(), data, format="json")


class WorkflowTests(Base):
    def test_an_operation_of_the_types_kind_then_the_superior_validates(self):
        for type_suspension, agent in ((self.dispo, self.juriste), (self.deta, self.attache_baut)):
            with self.subTest(type_suspension.code):
                row = self.suspension(type_suspension=type_suspension, agent=agent.agent,
                                      fin=date(2024, 6, 30))  # fmt: skip
                operation = self.entrer(row)
                self.assertEqual((operation.type_operation, operation.statut),
                                 (type_suspension.evenement, S.BROUILLON))  # fmt: skip
                with self.assertRaisesMessage(ValidationError, "Décision"):
                    services.soumettre(operation, self.attache)
                self.decision(row)
                operation = services.soumettre(operation, self.attache)
                self.assertFalse(operation.approbation_requise)
                with self.assertRaises(PermissionDenied):
                    services.valider(operation, self.attache)
                self.assertEqual(services.valider(operation, self.chef_bureau).statut, S.VALIDEE)

    def test_a_reprise_opens_its_own_operation(self):
        suspension = self.saisir(agent=self.juriste.agent)
        row = self.reprise(suspension, date(2025, 1, 1))
        operation = self.entrer(row)
        self.assertEqual(operation.type_operation, TypeOperation.REPRISE)
        with self.assertRaisesMessage(ValidationError, "Décision"):
            services.soumettre(operation, self.attache)

    def test_the_approval_rules_exist_and_are_off(self):
        for code in ("disponibilite", "detachement", "reprise"):
            self.assertFalse(RegleApprobation.objects.get(type_operation=code)
                             .approbation_direction_rh)  # fmt: skip


class TimelineTests(Base):
    def test_suspension_renewal_and_reprise_are_events(self):
        agent = self.juriste.agent
        first = self.saisir(agent=agent)
        renewal = self.suspension(date(2026, 1, 1), date(2026, 6, 30), renouvelle=first,
                                  agent=agent)  # fmt: skip
        renewal.save()
        renewal = self.attacher(renewal, "disponibilite", S.VALIDEE)
        self.reprendre(renewal, date(2026, 3, 1))
        events = evenements_de(prefetch_evenements(Agent.objects.filter(pk=agent.pk)).get())
        kinds = [(e.modele, e.evenement, e.date) for e in events
                 if e.modele in ("suspension", "reprise")]  # fmt: skip
        self.assertEqual(kinds, [("reprise", "reprise", date(2026, 3, 1)),
                                 ("suspension", "disponibilite", date(2026, 1, 1)),
                                 ("suspension", "disponibilite", date(2024, 1, 1))])  # fmt: skip
        details = etat_json(etat_pieces(renewal))["details"]
        self.assertEqual((details["type_nom"], details["renouvelle"]),
                         ("Mise en disponibilité", first.pk))  # fmt: skip
        self.assertTrue(etat_pieces(first).pieces[0].obligatoire)


class ApiTests(Base):
    def test_create_list_and_today_state(self):
        response = self.nouvelle()
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["operation"]["type_operation"], "disponibilite")
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["evenement"], "disponibilite")
        self.assertFalse(body[0]["en_cours"])  # a draft
        self.assertIsNone(body[0]["reprise"])

    def test_chains_with_renewals_reprise_and_reprise_awaited(self):
        agent = self.juriste.agent
        today = timezone.localdate()
        old = self.saisir(date(2018, 1, 1), date(2018, 6, 30), agent=agent)
        self.reprendre(old, date(2018, 7, 1))
        current = self.saisir(today - timedelta(days=60), today - timedelta(days=10),
                              type_suspension=self.deta, agent=agent)  # fmt: skip
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual([c["id"] for c in body], [current.pk, old.pk])
        self.assertTrue(body[0]["en_cours"])
        self.assertEqual(body[0]["reprise_attendue"],
                         (current.date_fin + timedelta(days=1)).isoformat())  # fmt: skip
        self.assertFalse(body[1]["en_cours"])
        self.assertEqual(body[1]["reprise"]["date_reprise"], "2018-07-01")

    def test_the_detail_flags_an_awaited_reprise(self):
        today = timezone.localdate()
        url = f"/api/agents/{self.juriste.agent.pk}/"
        self.assertIsNone(self.api(self.attache).get(url).json()["reprise_attendue"])
        row = self.saisir(today - timedelta(days=60), today - timedelta(days=10),
                          type_suspension=self.deta, agent=self.juriste.agent)  # fmt: skip
        body = self.api(self.attache).get(url).json()
        self.assertEqual((body["statut"], body["reprise_attendue"]),
                         ("detache", (row.date_fin + timedelta(days=1)).isoformat()))  # fmt: skip

    def test_errors_in_french_and_the_renewal_limit(self):
        missing = self.nouvelle(reference_decision="", date_decision=None)
        self.assertEqual(missing.status_code, 400)
        self.assertIn("reference_decision", missing.json())
        agent = self.juriste.agent
        first = self.saisir(agent=agent)
        renewal = self.suspension(date(2026, 1, 1), date(2026, 6, 30), renouvelle=first,
                                  agent=agent)  # fmt: skip
        renewal.save()
        self.attacher(renewal, "disponibilite", S.VALIDEE)
        again = self.nouvelle(date_debut="2026-07-01", date_fin="2026-12-31",
                              renouvelle=renewal.pk)  # fmt: skip
        limite = RENOUVELLEMENT_LIMITE.format(type="Mise en disponibilité", n=1)
        self.assertEqual(again.json()["renouvelle"], [limite])

    def test_correct_draft_frozen_once_submitted(self):
        pk = self.nouvelle().json()["id"]
        ok = self.api(self.attache).patch(self.url(pk=pk), {"date_fin": "2025-06-30"},
                                          format="json")  # fmt: skip
        self.assertEqual(ok.status_code, 200, ok.json())
        row = Suspension.objects.get(pk=pk)
        self.decision(row)
        services.soumettre(row.operation, self.attache)
        frozen = self.api(self.attache).patch(self.url(pk=pk), {"date_fin": "2025-03-31"},
                                              format="json")  # fmt: skip
        self.assertEqual(frozen.json(), {"non_field_errors": [SUSPENSION_EN_VALIDATION]})
        script = self.suspension(date(2030, 1, 1), date(2030, 2, 1), agent=self.attache_baut.agent,
                                 circuit=False)  # fmt: skip
        script.save()
        other = self.api(self.attache).patch(
            self.url(agent=self.attache_baut.agent, pk=script.pk), {}, format="json"
        )
        self.assertEqual(other.json(), {"non_field_errors": [PAS_UNE_SUSPENSION]})

    def test_a_reprise_through_the_api(self):
        suspension = self.saisir(agent=self.juriste.agent)
        response = self.api(self.attache).post(self.url("reprises"), {
            "suspension": suspension.pk, "date_reprise": "2025-01-01",
            "reference_decision": "DEC/R/2", "date_decision": "2024-12-20",
        }, format="json")  # fmt: skip
        self.assertEqual(response.status_code, 201, response.json())
        self.assertEqual(response.json()["operation"]["type_operation"], "reprise")
        self.assertEqual(Reprise.objects.get().suspension, suspension)


class AccessTests(Base):
    def test_only_gestion_de_carriere_writes(self):
        for name in ("Administration du personnel", "Rémunération", "Social", "Formation",
                     "Direction RH", "Auditeur"):  # fmt: skip
            with self.subTest(name):
                user = member(f"u-{name}", name)
                for quoi in ("suspensions", "reprises"):
                    response = self.api(user).post(self.url(quoi), {}, format="json")
                    self.assertEqual(response.status_code, 403)

    def test_readers_read_anonymous_refused(self):
        user = member("r-auditeur", "Auditeur")
        self.assertEqual(self.api(user).get(self.url()).status_code, 200)
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_audited_with_the_author(self):
        pk = self.nouvelle().json()["id"]
        self.api(self.attache).patch(self.url(pk=pk), {"reference_decision": "DEC/S/5"},
                                     format="json")  # fmt: skip
        rows = EntreeAudit.objects.filter(table__model="suspension", objet_id=pk)
        expected = {("creation", self.attache.pk), ("modification", self.attache.pk)}
        self.assertEqual(set(rows.values_list("action", "auteur")), expected)
