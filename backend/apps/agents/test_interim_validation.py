"""Interims under the validation workflow. See specs/2026-12-01-interim-assignments
(D8 to D10)."""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.referentiels.models import Cle, Parametre, PieceRequise, TypeDocument
from apps.validations import services
from apps.validations.models import RegleApprobation, TypeOperation
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import Agent, Interim, PieceJointe
from .pieces import etat_pieces
from .serializers import etat_json
from .validation import ouvrir_operation

DEBUT = date(2026, 3, 1)
FIN = date(2026, 3, 31)


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        PieceRequise.objects.create(evenement="interim", type_document=cls.dec,
                                    obligatoire=True, date_ouverture=D2015)  # fmt: skip

    pieces = 0

    def assurer(self, agent=None, unite=None, fonction=None, debut=DEBUT, fin=FIN, auteur=None):
        """An interim entered through the workflow, with its operation opened."""
        auteur = auteur or self.attache
        row = Interim(agent=agent or self.juriste.agent, unite=unite or self.bcar,
                      fonction=fonction or self.f_cb, date_debut=debut, date_fin=fin,
                      reference_decision="DEC/INT/4", date_decision=date(2026, 2, 10),
                      cree_par=auteur, modifie_par=auteur)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        return row, ouvrir_operation(row, auteur)

    def decision(self, row):
        Base.pieces += 1
        content = b"%PDF-1.4 decision interim " + str(Base.pieces).encode()
        document = create_document(row.agent, self.dec, SimpleUploadedFile("dec.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()


class WorkflowTests(Base):
    def test_opens_an_interim_operation_in_draft(self):
        row, operation = self.assurer()
        self.assertEqual((operation.type_operation, operation.statut, operation.agent),
                         (TypeOperation.INTERIM, S.BROUILLON, self.juriste.agent))  # fmt: skip
        self.assertEqual(Interim.objects.get(pk=row.pk).operation, operation)

    def test_submission_needs_the_decision_then_the_superior_ends_it(self):
        row, operation = self.assurer()
        with self.assertRaisesMessage(ValidationError, "Décision"):
            services.soumettre(operation, self.attache)
        self.decision(row)
        operation = services.soumettre(operation, self.attache)
        self.assertFalse(operation.approbation_requise)
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.attache)
        self.assertEqual(services.valider(operation, self.chef_bureau).statut, S.VALIDEE)

    def test_the_approval_rule_exists_and_is_off(self):
        regle = RegleApprobation.objects.get(type_operation=TypeOperation.INTERIM)
        self.assertFalse(regle.approbation_direction_rh)

    def test_in_force_once_validated(self):
        row, operation = self.assurer()
        self.decision(row)
        operation = services.soumettre(operation, self.attache)
        self.assertFalse(Interim.objects.en_vigueur(DEBUT).exists())
        services.valider(operation, self.chef_bureau)
        self.assertEqual(list(Interim.objects.en_vigueur(DEBUT)), [row])


class TimelineTests(Base):
    def test_the_interim_is_an_event_of_its_holder(self):
        row, _ = self.assurer()
        agent = prefetch_evenements(Agent.objects.filter(pk=self.juriste.agent.pk)).get()
        event = next(e for e in evenements_de(agent) if e.modele == "interim")
        self.assertEqual((event.objet, event.evenement, event.date), (row, "interim", DEBUT))
        self.assertEqual(event.evenement_libelle, "Intérim")

    def test_the_details_name_the_post_the_holder_and_the_decision(self):
        row, _ = self.assurer()
        details = etat_json(etat_pieces(row))["details"]
        self.assertEqual(details["fonction_code"], "CB")
        self.assertEqual(details["unite_code"], "BCAR")
        self.assertEqual(details["titulaire_nom"], "chef_bureau")
        self.assertEqual((details["date_debut"], details["date_fin"]), ("2026-03-01", "2026-03-31"))
        self.assertEqual((details["reference_decision"], details["date_decision"]),
                         ("DEC/INT/4", "2026-02-10"))  # fmt: skip

    def test_a_vacant_post_has_no_holder(self):
        row, _ = self.assurer(unite=self.baut)
        self.assertIsNone(etat_json(etat_pieces(row))["details"]["titulaire_nom"])
