"""The end of a dependant's status under the workflow, and the dependants in force.
See specs/2026-11-27-end-of-dependant-status (D5 to D9)."""

from datetime import date, timedelta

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
from .models import EN_VALIDATION_MSG, Agent, Conjoint, Enfant, FinDependance, PieceJointe
from .pieces import etat_pieces
from .validation import ouvrir_operation

M = FinDependance.Motif


class Base(Hierarchie):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Parametre.objects.create(cle=Cle.TAILLE_MAX_PIECE, valeur=10, date_ouverture=D2015)
        cls.types = {
            code: TypeDocument.objects.create(code=code, nom=nom, date_ouverture=D2015)
            for code, nom in (("ADC", "Acte de décès"), ("JDV", "Jugement de divorce"),
                              ("AMA", "Acte de mariage"))
        }  # fmt: skip
        for code in ("ADC", "JDV"):
            PieceRequise.objects.create(evenement="fin_dependance", type_document=cls.types[code],
                                        obligatoire=False, date_ouverture=D2015)  # fmt: skip
        cls.parent = cls.agent("Parent")
        # Entered before the workflow: already dependants.
        cls.epouse = Conjoint.objects.create(
            agent=cls.parent, nom="Mbuyi", lieu_naissance="Kananga",
            date_naissance=date(1985, 1, 1), date_mariage=date(2008, 1, 1),
        )  # fmt: skip
        cls.enfant = Enfant.objects.create(agent=cls.parent, nom="Kabedi", sexe="F",
                                           date_naissance=date(2010, 1, 1),
                                           lieu_naissance="Kinshasa")  # fmt: skip

    actes = 0

    def fin(self, dependant, motif, jour=date(2024, 3, 1), auteur=None):
        auteur = auteur or self.attache
        champ = "conjoint" if isinstance(dependant, Conjoint) else "enfant"
        row = FinDependance.objects.create(agent=self.parent, motif=motif, date_fin=jour,
                                           cree_par=auteur, modifie_par=auteur,
                                           **{champ: dependant})  # fmt: skip
        return row, ouvrir_operation(row, auteur)

    def acte(self, row, code):
        Base.actes += 1
        content = b"%PDF-1.4 fin " + str(Base.actes).encode()
        document = create_document(self.parent, self.types[code],
                                   SimpleUploadedFile("acte.pdf", content))  # fmt: skip
        PieceJointe(document=document, evenement_objet=row).save()

    def a_charge(self, jour):
        agent = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
        return agent.conjoint_a_charge(jour), agent.enfants_a_charge(jour)


class EventTests(Base):
    def test_the_piece_of_each_cause(self):
        for dependant, motif, code in ((self.epouse, M.DIVORCE, "JDV"),
                                       (self.enfant, M.MARIAGE_ENFANT, "AMA")):  # fmt: skip
            with self.subTest(motif=motif):
                row, operation = self.fin(dependant, motif)
                self.assertEqual(operation.type_operation, "fin_dependance")
                etat = etat_pieces(row)
                self.assertEqual(etat.manquantes, [code])
                self.assertEqual(etat.evenement.evenement_libelle, "Fin de qualité de dépendant")

    def test_a_death_needs_the_death_certificate_not_the_judgment(self):
        row, _ = self.fin(self.epouse, M.DECES)
        etat = etat_pieces(row)
        self.assertEqual(etat.manquantes, ["ADC"])
        self.assertFalse(next(p for p in etat.pieces if p.code == "JDV").obligatoire)

    def test_submission_needs_the_piece_then_frozen(self):
        row, operation = self.fin(self.enfant, M.MARIAGE_ENFANT)
        with self.assertRaisesMessage(ValidationError, "Acte de mariage"):
            services.soumettre(operation, self.attache)
        self.acte(row, "AMA")
        operation = services.soumettre(operation, self.attache)
        self.assertEqual(operation.statut, S.SOUMISE)
        self.assertFalse(operation.approbation_requise)
        validateurs = circuit.validateurs(self.attache, timezone.localdate())
        self.assertEqual([u.username for u in validateurs], ["chef_bureau"])
        row = FinDependance.objects.get(pk=row.pk)
        row.date_fin = date(2024, 4, 1)
        with self.assertRaisesMessage(ValidationError, EN_VALIDATION_MSG):
            row.save()

    def test_on_the_timeline_dated_on_the_end(self):
        self.fin(self.epouse, M.DECES, date(2023, 5, 5))
        agent = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
        event = next(e for e in evenements_de(agent) if e.modele == "findependance")
        self.assertEqual((event.evenement, event.date), ("fin_dependance", date(2023, 5, 5)))


class InForceTests(Base):
    def test_until_the_validated_end(self):
        row, operation = self.fin(self.epouse, M.DECES, date(2024, 3, 1))
        self.acte(row, "ADC")
        today = timezone.localdate()
        self.assertEqual(self.a_charge(today)[0], self.epouse)  # a draft end changes nothing
        operation = services.soumettre(operation, self.attache)
        self.assertEqual(self.a_charge(today)[0], self.epouse)  # nor one under validation
        services.valider(operation, self.chef_bureau)
        self.assertEqual(self.a_charge(date(2024, 2, 29))[0], self.epouse)
        self.assertIsNone(self.a_charge(date(2024, 3, 1))[0])
        self.assertIsNone(Agent.objects.get(pk=self.parent.pk).conjoint_a_charge(today))

    def test_a_child_until_the_age_limit(self):
        anniversaire = date(2035, 1, 1)  # 25 completed years
        veille = anniversaire - timedelta(days=1)
        self.assertEqual(self.a_charge(anniversaire)[1], [self.enfant])  # no parameter: no limit
        Parametre.objects.create(cle=Cle.AGE_LIMITE_ENFANT, valeur=25, date_ouverture=D2015)
        self.assertEqual(self.a_charge(veille)[1], [self.enfant])
        self.assertEqual(self.a_charge(anniversaire)[1], [])
        self.assertEqual(Agent.objects.get(pk=self.parent.pk).enfants_a_charge(anniversaire), [])

    def test_queries_fixed_with_the_ends(self):
        def count():
            with CaptureQueriesContext(connection) as ctx:
                agent = prefetch_evenements(Agent.objects.filter(pk=self.parent.pk)).get()
                evenements_de(agent)
                agent.conjoint_a_charge(timezone.localdate())
            return len(ctx)

        self.fin(self.epouse, M.DECES)
        before = count()  # with one end: its pieces are prefetched
        self.fin(self.enfant, M.DECES)
        self.assertEqual(count(), before)
