"""Submitting, validating, approving, rejecting. See specs/2026-11-26-validation-workflow
(D6 to D11)."""

from unittest import mock

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from apps.audit.models import EntreeAudit

from . import circuit, services
from .models import Decision, Operation, RegleApprobation, TypeOperation
from .models import StatutOperation as S
from .testing import Hierarchie


def messages(error) -> list[str]:
    return error.messages


class Base(Hierarchie):
    def refresh(self, operation):
        return Operation.objects.get(pk=operation.pk)

    def soumise(self, auteur=None, type_operation=TypeOperation.MUTATION):
        operation = self.operation(auteur or self.attache, type_operation)
        return services.soumettre(operation, auteur or self.attache)


class SubmissionTests(Base):
    def test_the_author_submits_a_draft(self):
        operation = self.soumise()
        self.assertEqual(operation.statut, S.SOUMISE)
        self.assertIsNotNone(operation.date_soumission)
        decision = operation.decisions.get()
        self.assertEqual((decision.etape, decision.cree_par), ("soumission", self.attache))

    def test_only_the_author(self):
        operation = self.operation(self.attache)
        with self.assertRaises(PermissionDenied):
            services.soumettre(operation, self.chef_bureau)

    def test_without_validator_or_agent(self):
        operation = self.operation(self.directeur)
        with self.assertRaisesMessage(ValidationError, circuit.AUCUN_SUPERIEUR):
            services.soumettre(operation, self.directeur)
        sans_agent = type(self.attache).objects.create_user("sans_agent")
        draft = self.operation(sans_agent, agent=self.attache.agent)
        with self.assertRaisesMessage(ValidationError, circuit.SANS_AGENT):
            services.soumettre(draft, sans_agent)

    def test_only_drafts_and_rejected(self):
        operation = self.soumise()
        with self.assertRaisesMessage(ValidationError, services.NON_SOUMISE):
            services.soumettre(operation, self.attache)

    def test_checks_of_the_kind_block_it(self):
        operation = self.operation(self.attache)
        with mock.patch.object(services, "verifications", [lambda op: ["Pièce manquante : X."]]):
            with self.assertRaisesMessage(ValidationError, "Pièce manquante : X."):
                services.soumettre(operation, self.attache)
        self.assertEqual(self.refresh(operation).statut, S.BROUILLON)
        self.assertFalse(Decision.objects.exists())

    def test_the_approval_rule_is_read_at_submission(self):
        engagement = self.soumise(type_operation=TypeOperation.ENGAGEMENT)
        mutation = self.soumise(type_operation=TypeOperation.MUTATION)
        self.assertEqual((engagement.approbation_requise, mutation.approbation_requise),
                         (True, False))  # fmt: skip
        regle = RegleApprobation.objects.get(type_operation=TypeOperation.MUTATION)
        regle.approbation_direction_rh = True
        regle.save()
        self.assertFalse(self.refresh(mutation).approbation_requise)  # already submitted
        self.assertTrue(self.soumise().approbation_requise)


class DecisionTests(Base):
    def test_validation_without_approval_ends_it(self):
        operation = services.valider(self.soumise(), self.chef_bureau)
        self.assertEqual(operation.statut, S.VALIDEE)
        self.assertEqual(
            [(d.etape, d.resultat) for d in operation.decisions.all()],
            [("soumission", "soumise"), ("validation", "validee")],
        )

    def test_approval_goes_to_the_directeur(self):
        operation = self.soumise(type_operation=TypeOperation.ENGAGEMENT)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(operation.statut, S.A_APPROUVER)
        for user in (self.chef_bureau, self.chef_service):
            with self.subTest(user.username), self.assertRaises(PermissionDenied):
                services.valider(operation, user)
        operation = services.valider(operation, self.directeur)
        self.assertEqual(operation.statut, S.VALIDEE)
        self.assertEqual(operation.decisions.last().etape, "approbation")

    def test_a_directeur_validates_and_approves_at_once(self):
        operation = self.soumise(self.chef_service, TypeOperation.ENGAGEMENT)
        operation = services.valider(operation, self.directeur)
        self.assertEqual(operation.statut, S.VALIDEE)
        decision = operation.decisions.last()
        self.assertEqual((decision.etape, decision.approbation_incluse), ("validation", True))

    def test_only_the_superior(self):
        operation = self.soumise()
        for user in (self.chef_service, self.directeur, self.juriste, self.attache_baut):
            with self.subTest(user.username), self.assertRaises(PermissionDenied):
                services.valider(operation, user)

    def test_the_author_never_decides(self):
        # The chef de bureau enters for another agent; even a higher function is not enough.
        operation = self.operation(self.chef_service, agent=self.attache.agent)
        operation = services.soumettre(operation, self.chef_service)
        with self.assertRaisesMessage(PermissionDenied, services.PAS_SOI_MEME):
            services.valider(operation, self.chef_service)
        self.assertFalse(services.peut_decider(operation, self.chef_service))

    def test_a_draft_cannot_be_decided(self):
        operation = self.operation(self.attache)
        with self.assertRaisesMessage(ValidationError, services.DEJA_TRAITEE):
            services.valider(operation, self.chef_bureau)

    def test_a_decided_step_cannot_be_decided_again(self):
        operation = self.soumise()
        services.valider(operation, self.chef_bureau)
        with self.assertRaisesMessage(ValidationError, services.DEJA_TRAITEE):
            services.valider(operation, self.chef_bureau)
        with self.assertRaisesMessage(ValidationError, services.DEJA_TRAITEE):
            services.rejeter(operation, self.chef_bureau, "Trop tard pour rejeter.")

    def test_checks_block_validation(self):
        operation = self.soumise()
        with mock.patch.object(services, "verifications", [lambda op: ["Pièce manquante : X."]]):
            with self.assertRaises(ValidationError):
                services.valider(operation, self.chef_bureau)
        self.assertEqual(self.refresh(operation).statut, S.SOUMISE)


class RejectionTests(Base):
    def test_reason_is_mandatory(self):
        operation = self.soumise()
        for motif in ("", "   ", "  Non.    "):
            with self.subTest(motif):
                with self.assertRaises(ValidationError) as caught:
                    services.rejeter(operation, self.chef_bureau, motif)
                self.assertEqual(
                    caught.exception.message_dict, {"motif": [services.MOTIF_TROP_COURT]}
                )

    def test_rejected_then_resubmitted_keeps_the_history(self):
        operation = services.rejeter(self.soumise(), self.chef_bureau, "  Date d'effet erronée.  ")
        self.assertEqual(operation.statut, S.REJETEE)
        operation = services.soumettre(operation, self.attache)
        operation = services.valider(operation, self.chef_bureau)
        self.assertEqual(
            [(d.resultat, d.motif) for d in operation.decisions.all()],
            [("soumise", ""), ("rejetee", "Date d'effet erronée."), ("soumise", ""),
             ("validee", "")],
        )  # fmt: skip

    def test_the_directeur_rejects_at_approval(self):
        operation = services.valider(
            self.soumise(type_operation=TypeOperation.ENGAGEMENT), self.chef_bureau
        )
        operation = services.rejeter(operation, self.directeur, "Pièces à compléter.")
        self.assertEqual(operation.decisions.last().etape, "approbation")


class IntegrityTests(Base):
    def test_decisions_are_never_changed_nor_deleted(self):
        decision = self.soumise().decisions.get()
        decision.motif = "x"
        with self.assertRaises(PermissionError):
            decision.save()
        with self.assertRaises(PermissionError):
            decision.delete()

    def test_an_unmotivated_rejection_is_refused_by_the_database(self):
        operation = self.soumise()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Decision.objects.bulk_create(
                [Decision(operation=operation, etape="validation", resultat="rejetee")]
            )

    def test_operations_and_decisions_are_audited(self):
        operation = services.valider(self.soumise(), self.chef_bureau)
        for row, auteur in ((operation, self.chef_bureau),
                            (operation.decisions.last(), self.chef_bureau)):  # fmt: skip
            entry = (
                EntreeAudit.objects.filter(table__model=row._meta.model_name, objet_id=row.pk)
                .order_by("pk")
                .last()
            )
            self.assertEqual((entry.auteur, entry.module), (auteur, "agents"))

    def test_initial_rules(self):
        self.assertEqual(
            set(RegleApprobation.objects.filter(approbation_direction_rh=True)
                .values_list("type_operation", flat=True)),
            {"engagement", "promotion", "sortie", "sanction", "cloture_paie", "bascule_paie",
             "exclusion_soins", "plan_formation"},
        )  # fmt: skip
        self.assertEqual(RegleApprobation.objects.count(), 35)
