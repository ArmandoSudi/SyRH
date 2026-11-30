"""The child as an event under the validation workflow. See specs/2026-11-27-children
(D6 to D10)."""

from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.referentiels.models import Cle, Parametre, PieceRequise, TypeDocument
from apps.validations import circuit, services
from apps.validations.models import StatutOperation as S
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import EN_VALIDATION_MSG, PIECES_FIGEES, Agent, Enfant, PieceJointe
from .pieces import etat_pieces
from .validation import ouvrir_operation


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.ana = TypeDocument.objects.create(code="ANA", nom="Acte de naissance",
                                              date_ouverture=D2015)  # fmt: skip
        PieceRequise.objects.create(evenement="naissance", type_document=cls.ana,
                                    obligatoire=True, date_ouverture=D2015)  # fmt: skip
        cls.parent = cls.agent("Parent")

    actes = 0

    def enfant(self, prenom="Grâce", naissance=date(2016, 2, 3), auteur=None):
        auteur = auteur or self.attache
        row = Enfant.objects.create(agent=self.parent, nom="Mbuyi", prenom=prenom, sexe="F",
                                    date_naissance=naissance, lieu_naissance="Kinshasa",
                                    cree_par=auteur, modifie_par=auteur)  # fmt: skip
        return row, ouvrir_operation(row, auteur)

    def acte(self, row):
        Base.actes += 1
        content = b"%PDF-1.4 naissance " + str(Base.actes).encode()
        document = create_document(self.parent, self.ana, SimpleUploadedFile("acte.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()


class EventTests(Base):
    def test_a_naissance_dated_on_the_birth(self):
        row, operation = self.enfant()
        self.assertEqual((operation.type_operation, operation.statut), ("naissance", S.BROUILLON))
        agent = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
        event = next(e for e in evenements_de(agent) if e.modele == "enfant")
        self.assertEqual((event.evenement, event.date), ("naissance", date(2016, 2, 3)))
        self.assertEqual(event.evenement_libelle, "Naissance")
        self.assertEqual(etat_pieces(row).manquantes, ["ANA"])

    def test_submission_needs_the_certificate(self):
        row, operation = self.enfant()
        with self.assertRaisesMessage(ValidationError, "Acte de naissance"):
            services.soumettre(operation, self.attache)
        self.acte(row)
        operation = services.soumettre(operation, self.attache)
        self.assertEqual(operation.statut, S.SOUMISE)
        self.assertFalse(operation.approbation_requise)
        validateurs = circuit.validateurs(self.attache, timezone.localdate())
        self.assertEqual([u.username for u in validateurs], ["chef_bureau"])

    def test_frozen_once_submitted(self):
        row, operation = self.enfant()
        self.acte(row)
        services.soumettre(operation, self.attache)
        row = Enfant.objects.get(pk=row.pk)
        row.lieu_naissance = "Matadi"
        with self.assertRaisesMessage(ValidationError, EN_VALIDATION_MSG):
            row.save()
        with self.assertRaisesMessage(ValidationError, PIECES_FIGEES):
            self.acte(row)

    def test_dependants_only_once_validated_oldest_first(self):
        cadet, op_cadet = self.enfant("Cadet", date(2019, 1, 1))
        aine, op_aine = self.enfant("Aîné", date(2014, 1, 1))
        brouillon, _ = self.enfant("Brouillon", date(2020, 1, 1))
        for row, operation in ((cadet, op_cadet), (aine, op_aine)):
            self.acte(row)
            services.valider(services.soumettre(operation, self.attache), self.chef_bureau)
        self.assertEqual(
            Agent.objects.get(pk=self.parent.pk).enfants_a_charge(timezone.localdate()),
            [aine, cadet],
        )
        prefetched = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
        self.assertEqual(prefetched.enfants_a_charge(timezone.localdate()), [aine, cadet])

    def test_events_query_count_fixed(self):
        def count():
            with CaptureQueriesContext(connection) as ctx:
                agent = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
                evenements_de(agent)
            return len(ctx)

        self.enfant("Un", date(2015, 1, 1))
        before = count()
        self.enfant("Deux", date(2016, 1, 1))
        self.enfant("Trois", date(2017, 1, 1))
        self.assertEqual(count(), before)
