"""The exit under the workflow and through the API. See specs/2026-12-02-exit (D12 to D15)."""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.audit.models import EntreeAudit
from apps.referentiels.models import Cle, MotifSortie, Parametre
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015

from .carriere_views import SORTIE_EN_VALIDATION
from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import Agent, Conjoint, Enfant, PieceJointe, Sortie
from .pieces import etat_pieces
from .serializers import etat_json
from .test_access import member
from .test_sortie_agent import Base as SortieBase
from .validation import ouvrir_operation


class Base(SortieBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        Parametre.objects.create(cle=Cle.AGE_LIMITE_ENFANT, valeur=25, date_ouverture=D2015)

    pieces = 0

    def piece(self, row, type_document):
        Base.pieces += 1
        content = b"%PDF-1.4 sortie " + str(Base.pieces).encode()
        document = create_document(row.agent, type_document,
                                   SimpleUploadedFile("piece.pdf", content))  # fmt: skip
        PieceJointe(document=document, evenement_objet=row).save()

    def api(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    def url(self, agent=None, pk=None):
        base = f"/api/agents/{(agent or self.juriste.agent).pk}/sortie/"
        return f"{base}{pk}/" if pk else base

    def nouvelle(self, **extra):
        data = {"motif": self.retraite.pk, "date_sortie": "2025-06-30",
                "reference_decision": "DEC/SOR/4", "date_decision": "2025-05-15",
                **extra}  # fmt: skip
        return self.api(self.attache).post(self.url(), data, format="json")


class WorkflowTests(Base):
    def test_validated_by_the_superior_then_approved_by_the_directeur(self):
        row = self.sortie(agent=self.juriste.agent)
        row.cree_par = row.modifie_par = self.attache
        row.full_clean()
        row.save()
        operation = ouvrir_operation(row, self.attache)
        self.assertEqual((operation.type_operation, operation.statut),
                         (TypeOperation.SORTIE, S.BROUILLON))  # fmt: skip
        with self.assertRaisesMessage(ValidationError, "Décision de retraite"):
            services.soumettre(operation, self.attache)
        self.piece(row, self.drt)
        operation = services.soumettre(operation, self.attache)
        self.assertTrue(operation.approbation_requise)
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.attache)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, S.A_APPROUVER)
        self.assertEqual(services.valider(operation, self.directeur).statut, S.VALIDEE)

    def test_the_timeline_shows_the_sortie(self):
        row = self.sortir(agent=self.juriste.agent)
        agent = prefetch_evenements(Agent.objects.filter(pk=self.juriste.agent.pk)).get()
        event = next(e for e in evenements_de(agent) if e.modele == "sortie")
        self.assertEqual(
            (event.objet, event.evenement, event.date), (row, "sortie", row.date_sortie)
        )
        details = etat_json(etat_pieces(row))["details"]
        self.assertEqual((details["motif_nom"], details["reference_decision"]),
                         ("Retraite", "DEC/SOR/1"))  # fmt: skip


class ApiTests(Base):
    def test_create_read_correct_frozen(self):
        self.assertIsNone(self.api(self.attache).get(self.url()).json())
        response = self.nouvelle()
        self.assertEqual(response.status_code, 201, response.json())
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual((body["motif_code"], body["retraite"], body["operation"]["statut"]),
                         ("RET", True, "brouillon"))  # fmt: skip
        self.assertEqual(body["ayants_droit"], [])
        pk = body["id"]
        ok = self.api(self.attache).patch(self.url(pk=pk), {"date_sortie": "2025-07-31"},
                                          format="json")  # fmt: skip
        self.assertEqual(ok.status_code, 200, ok.json())
        row = Sortie.objects.get(pk=pk)
        self.piece(row, self.drt)
        services.soumettre(row.operation, self.attache)
        frozen = self.api(self.attache).patch(self.url(pk=pk), {"date_sortie": "2025-08-31"},
                                              format="json")  # fmt: skip
        self.assertEqual(frozen.json(), {"non_field_errors": [SORTIE_EN_VALIDATION]})

    def test_errors_in_french(self):
        missing = self.nouvelle(reference_decision="", date_decision=None)
        self.assertEqual(missing.status_code, 400)
        self.assertIn("reference_decision", missing.json())

    def test_a_reason_not_for_agents_is_refused_under_motif(self):
        fin_stage = MotifSortie.objects.create(code="FIN-STA", nom="Fin de stage",
                                               type_document=self.drt, agents=False,
                                               stagiaires=True,
                                               date_ouverture=D2015)  # fmt: skip
        refused = self.nouvelle(motif=fin_stage.pk)
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(
            refused.json()["motif"], ["Le motif « FIN-STA » ne s'applique pas aux agents."]
        )
        self.assertFalse(Sortie.objects.exists())

        # Other profiles are refused before the reason is looked at (P3).
        auditeur = member("u-auditeur-motif", "Auditeur")
        data = {"motif": fin_stage.pk, "date_sortie": "2025-06-30",
                "reference_decision": "DEC/SOR/4", "date_decision": "2025-05-15"}  # fmt: skip
        self.assertEqual(self.api(auditeur).post(self.url(), data, format="json").status_code, 403)

    def test_a_death_lists_the_dependants_on_that_day(self):
        agent = self.juriste.agent
        Conjoint.objects.create(agent=agent, nom="Épouse", prenom="A",
                                date_naissance=date(1988, 1, 1), lieu_naissance="K",
                                date_mariage=date(2010, 1, 1))  # fmt: skip
        Enfant.objects.create(agent=agent, nom="Enfant", prenom="B", sexe="F",
                              date_naissance=date(2012, 5, 1), lieu_naissance="K")  # fmt: skip
        # Born after the death: not an ayant droit on that day.
        Enfant.objects.create(agent=agent, nom="Cadet", prenom="C", sexe="M",
                              date_naissance=date(2025, 9, 1), lieu_naissance="K")  # fmt: skip
        self.nouvelle(motif=self.deces.pk)
        body = self.api(self.attache).get(self.url()).json()
        self.assertEqual([(a["lien"], a["nom"]) for a in body["ayants_droit"]],
                         [("Épouse", "Épouse A"), ("Fille", "Enfant B")])  # fmt: skip


class AccessTests(Base):
    def test_only_gestion_de_carriere_writes(self):
        for name in ("Administration du personnel", "Rémunération", "Social", "Direction RH",
                     "Auditeur"):  # fmt: skip
            with self.subTest(name):
                user = member(f"u-{name}", name)
                self.assertEqual(self.api(user).post(self.url(), {}, format="json").status_code,
                                 403)  # fmt: skip

    def test_readers_read_anonymous_refused(self):
        self.assertEqual(self.api(member("r", "Auditeur")).get(self.url()).status_code, 200)
        self.assertEqual(self.api().get(self.url()).status_code, 401)

    def test_audited_with_the_author(self):
        pk = self.nouvelle().json()["id"]
        rows = EntreeAudit.objects.filter(table__model="sortie", objet_id=pk)
        self.assertIn(("creation", self.attache.pk), set(rows.values_list("action", "auteur")))
