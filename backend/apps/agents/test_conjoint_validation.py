"""The wife as an event under the validation workflow. See specs/2026-11-27-wife (D5 to D8)."""

from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.referentiels.models import Cle, Parametre, PieceRequise, TypeDocument
from apps.validations import circuit, services
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import EN_VALIDATION_MSG, PIECES_FIGEES, Agent, Conjoint, PieceJointe
from .pieces import etat_pieces
from .validation import ouvrir_operation


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.ama = TypeDocument.objects.create(code="AMA", nom="Acte de mariage",
                                              date_ouverture=D2015)  # fmt: skip
        PieceRequise.objects.create(evenement="mariage", type_document=cls.ama, obligatoire=True,
                                    date_ouverture=D2015)  # fmt: skip
        cls.mari = cls.agent("Mari")

    actes = 0

    def epouse(self, auteur=None):
        auteur = auteur or self.attache
        row = Conjoint.objects.create(agent=self.mari, nom="Mbuyi", date_naissance=date(1990, 1, 1),
                                      lieu_naissance="Kananga", date_mariage=date(2015, 6, 6),
                                      cree_par=auteur, modifie_par=auteur)  # fmt: skip
        return row, ouvrir_operation(row, auteur)

    def acte(self, row):
        Base.actes += 1
        content = b"%PDF-1.4 acte " + str(Base.actes).encode()
        document = create_document(self.mari, self.ama, SimpleUploadedFile("acte.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()


class EventTests(Base):
    def test_a_mariage_dated_on_the_marriage(self):
        row, operation = self.epouse()
        self.assertEqual((operation.type_operation, operation.statut), ("mariage", S.BROUILLON))
        agent = prefetch_evenements(Agent.objects.filter(pk=self.mari.pk)).get()
        event = next(e for e in evenements_de(agent) if e.modele == "conjoint")
        self.assertEqual((event.evenement, event.date), ("mariage", date(2015, 6, 6)))
        self.assertEqual(event.evenement_libelle, "Mariage")
        self.assertEqual(etat_pieces(row).manquantes, ["AMA"])

    def test_submission_needs_the_certificate(self):
        row, operation = self.epouse()
        with self.assertRaisesMessage(ValidationError, "Acte de mariage"):
            services.soumettre(operation, self.attache)
        self.acte(row)
        operation = services.soumettre(operation, self.attache)
        self.assertEqual(operation.statut, S.SOUMISE)
        self.assertFalse(operation.approbation_requise)
        validateurs = circuit.validateurs(self.attache, timezone.localdate())
        self.assertEqual([u.username for u in validateurs], ["chef_bureau"])

    def test_frozen_once_submitted(self):
        row, operation = self.epouse()
        self.acte(row)
        services.soumettre(operation, self.attache)
        row = Conjoint.objects.get(pk=row.pk)
        row.prenom = "Ruth"
        with self.assertRaisesMessage(ValidationError, EN_VALIDATION_MSG):
            row.save()
        with self.assertRaisesMessage(ValidationError, PIECES_FIGEES):
            self.acte(row)

    def test_a_dependant_only_once_validated(self):
        row, operation = self.epouse()
        self.acte(row)
        self.assertIsNone(
            Agent.objects.get(pk=self.mari.pk).conjoint_a_charge(timezone.localdate())
        )
        services.valider(services.soumettre(operation, self.attache), self.chef_bureau)
        self.assertEqual(
            Agent.objects.get(pk=self.mari.pk).conjoint_a_charge(timezone.localdate()), row
        )
        prefetched = prefetch_evenements(Agent.objects.filter(pk=self.mari.pk)).get()
        self.assertEqual(prefetched.conjoint_a_charge(timezone.localdate()), row)
