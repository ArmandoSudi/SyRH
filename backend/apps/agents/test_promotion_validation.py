"""Promotions and advancements under the validation workflow. See
specs/2026-12-01-promotions (D8 to D11, D15)."""

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.referentiels.models import (
    Categorie,
    Cle,
    Echelon,
    Grade,
    Parametre,
    PieceRequise,
    TypeDocument,
)
from apps.validations import services
from apps.validations.models import StatutOperation as S
from apps.validations.models import TypeOperation
from apps.validations.testing import D2015, Hierarchie

from .documents import create_document
from .evenements import evenements_de, prefetch_evenements
from .models import Agent, Classement, Contrat, PieceJointe
from .pieces import etat_pieces
from .serializers import etat_json
from .validation import ouvrir_operation

EMBAUCHE = date(2018, 1, 1)
DECIDE = date(2023, 1, 10)


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.dec = TypeDocument.objects.create(code="DEC", nom="Décision", date_ouverture=D2015)
        PieceRequise.objects.create(evenement="promotion", type_document=cls.dec,
                                    obligatoire=True, date_ouverture=D2015)  # fmt: skip
        PieceRequise.objects.create(evenement="avancement", type_document=cls.dec,
                                    obligatoire=False, date_ouverture=D2015)  # fmt: skip
        cat = Categorie.objects.create(code="A", nom="Cadres", rang=1, date_ouverture=D2015)
        at2 = Grade.objects.create(code="AT2", nom="Attaché 2", categorie=cat, rang=1,
                                   date_ouverture=D2015)  # fmt: skip
        at1 = Grade.objects.create(code="AT1", nom="Attaché 1", categorie=cat, rang=2,
                                   date_ouverture=D2015)  # fmt: skip
        cls.at2e1, cls.at2e2, cls.at1e1 = (
            Echelon.objects.create(grade=g, numero=n, date_ouverture=D2015)
            for g, n in ((at2, 1), (at2, 2), (at1, 1))
        )
        cls.promu = cls.agent("Promu")
        Contrat.objects.create(agent=cls.promu, type_contrat=cls.cdi, date_debut=EMBAUCHE)
        cls.embauche = Classement.objects.create(
            agent=cls.promu, echelon=cls.at2e1, date_effet=EMBAUCHE
        )

    pieces = 0

    def changer(self, jour, echelon, reference="", decide=None):
        row = Classement(agent=self.promu, echelon=echelon, date_effet=jour,
                         reference_decision=reference, date_decision=decide,
                         cree_par=self.attache, modifie_par=self.attache)  # fmt: skip
        row.circuit = True
        row.full_clean()
        row.save()
        return row, ouvrir_operation(row, self.attache)

    def decision(self, row):
        Base.pieces += 1
        content = b"%PDF-1.4 decision " + str(Base.pieces).encode()
        document = create_document(self.promu, self.dec, SimpleUploadedFile("dec.pdf", content))
        PieceJointe(document=document, evenement_objet=row).save()

    def actuel(self, jour):
        return Agent.objects.get(pk=self.promu.pk).classement_au(jour)


class PromotionWorkflowTests(Base):
    def test_submission_needs_the_decision_then_goes_to_approval(self):
        row, operation = self.changer(date(2023, 1, 1), self.at1e1, "DEC/2023/1", DECIDE)
        self.assertEqual(operation.type_operation, TypeOperation.PROMOTION)
        self.assertEqual(etat_pieces(row).manquantes, ["DEC"])
        with self.assertRaisesMessage(ValidationError, "Décision"):
            services.soumettre(operation, self.attache)
        self.decision(row)
        operation = services.soumettre(operation, self.attache)
        self.assertTrue(operation.approbation_requise)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, S.A_APPROUVER)
        operation = services.valider(operation, self.directeur)
        self.assertEqual(operation.statut, S.VALIDEE)

    def test_an_advancement_stops_at_the_superior(self):
        row, operation = self.changer(date(2023, 1, 1), self.at2e2)
        self.assertEqual(operation.type_operation, TypeOperation.AVANCEMENT)
        operation = services.soumettre(operation, self.attache)
        self.assertFalse(operation.approbation_requise)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, S.VALIDEE)

    def test_the_author_cannot_validate(self):
        row, operation = self.changer(date(2023, 1, 1), self.at2e2)
        operation = services.soumettre(operation, self.attache)
        with self.assertRaises(PermissionDenied):
            services.valider(operation, self.attache)


class InForceTests(Base):
    def test_old_classification_until_validated_and_effective(self):
        aujourdhui = timezone.localdate()
        row, operation = self.changer(date(2023, 1, 1), self.at2e2)
        self.assertEqual(self.actuel(aujourdhui), self.embauche)
        operation = services.soumettre(operation, self.attache)
        self.assertEqual(self.actuel(aujourdhui), self.embauche)
        services.valider(operation, self.chef_bureau)
        self.assertEqual(self.actuel(date(2022, 12, 31)), self.embauche)
        self.assertEqual(self.actuel(date(2023, 1, 1)), row)
        self.assertEqual(self.actuel(aujourdhui), row)


class TimelineTests(Base):
    def test_promotion_on_the_timeline_with_its_decision(self):
        row, _ = self.changer(date(2023, 1, 1), self.at1e1, "DEC/2023/1", DECIDE)
        agent = prefetch_evenements(Agent.objects.filter(pk=self.promu.pk)).get()
        event = next(e for e in evenements_de(agent) if e.objet.pk == row.pk)
        self.assertEqual(event.evenement, "promotion")
        details = etat_json(etat_pieces(row))["details"]
        self.assertEqual(details["reference_decision"], "DEC/2023/1")
        self.assertEqual(details["date_decision"], "2023-01-10")
