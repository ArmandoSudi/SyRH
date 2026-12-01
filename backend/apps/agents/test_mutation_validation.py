"""Transfers under the validation workflow. See specs/2026-12-01-transfers (D10 to D12, D15)."""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.referentiels.models import Cle, Parametre, PieceRequise, TypeDocument
from apps.validations import circuit, services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .models import Affectation, Agent, PieceJointe
from .pieces import etat_pieces
from .serializers import etat_json
from .validation import ouvrir_operation

JOUR = date(2026, 3, 1)


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        PieceRequise.objects.create(evenement="mutation", type_document=cls.dec,
                                    obligatoire=True, date_ouverture=D2015)  # fmt: skip

    pieces = 0

    def muter(self, agent, unite, fonction, jour=JOUR, auteur=None):
        auteur = auteur or self.attache
        row = Affectation(agent=agent, unite=unite, fonction=fonction, date_effet=jour,
                          reference_decision="DEC/2026/4", date_decision=date(2026, 2, 10),
                          cree_par=auteur, modifie_par=auteur)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        return row, ouvrir_operation(row, auteur)

    def decision(self, row):
        Base.pieces += 1
        content = b"%PDF-1.4 decision " + str(Base.pieces).encode()
        upload = SimpleUploadedFile("dec.pdf", content)
        document = create_document(row.agent, self.dec, upload)
        PieceJointe(document=document, evenement_objet=row).save()

    def valider_direct(self, operation):
        operation.statut = S.VALIDEE
        operation.save()


class WorkflowTests(Base):
    def test_submission_needs_the_decision_then_the_superior_ends_it(self):
        row, operation = self.muter(self.attache_baut.agent, self.bcar, self.f_atb)
        self.assertEqual((operation.type_operation, operation.statut),
                         (TypeOperation.MUTATION, S.BROUILLON))  # fmt: skip
        with self.assertRaisesMessage(ValidationError, "Décision"):
            services.soumettre(operation, self.attache)
        self.decision(row)
        operation = services.soumettre(operation, self.attache)
        self.assertFalse(operation.approbation_requise)
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.attache)
        self.assertEqual(services.valider(operation, self.chef_bureau).statut, S.VALIDEE)

    def test_in_force_only_once_validated_and_effective(self):
        agent = self.attache_baut.agent
        row, operation = self.muter(agent, self.bcar, self.f_atb)
        aujourdhui = timezone.localdate()
        self.assertEqual(Agent.objects.get(pk=agent.pk).affectation_au(aujourdhui).unite, self.baut)
        self.valider_direct(operation)
        fresh = Agent.objects.get(pk=agent.pk)
        self.assertEqual(fresh.affectation_au(date(2026, 2, 28)).unite, self.baut)
        self.assertEqual(fresh.affectation_au(aujourdhui), row)

    def test_the_timeline_shows_the_decision(self):
        row, _ = self.muter(self.attache_baut.agent, self.bcar, self.f_atb)
        details = etat_json(etat_pieces(row))["details"]
        self.assertEqual((details["reference_decision"], details["date_decision"]),
                         ("DEC/2026/4", "2026-02-10"))  # fmt: skip


class CircuitTests(Base):
    def test_pending_entries_follow_the_new_chef_de_bureau(self):
        entry = services.soumettre(
            self.operation(self.attache, TypeOperation.MUTATION, agent=self.agent("Cible")),
            self.attache,
        )
        aujourdhui = timezone.localdate()
        self.assertEqual([u.username for u in circuit.validateurs(self.attache, aujourdhui)],
                         ["chef_bureau"])  # fmt: skip
        _, sortie = self.muter(self.chef_bureau.agent, self.baut, self.f_cb)
        _, arrivee = self.muter(self.juriste.agent, self.bcar, self.f_cb)
        self.valider_direct(sortie)
        self.valider_direct(arrivee)
        self.assertEqual([u.username for u in circuit.validateurs(self.attache, aujourdhui)],
                         ["juriste"])  # fmt: skip
        with self.assertRaises(PermissionDenied):
            services.valider(entry, self.chef_bureau)
        self.assertEqual(services.valider(entry, self.juriste).statut, S.VALIDEE)
