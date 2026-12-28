"""The Validations page's API (validation workflow D18 to D20).

GET /api/validations/?boite=a_valider|mes_saisies|suivi, GET /api/validations/<id>/,
POST /api/validations/<id>/soumettre/, valider/, rejeter/ (motif),
GET /api/validations/compteur/, GET and PATCH /api/validations/regles/.
Everyone with the Agents module reads; who may act is decided by the services.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.permissions import HasModuleAccess
from apps.accounts.roles import module_permission
from apps.agents.comptes import pour_validations
from apps.core.mixins import request_author
from apps.formation import plans, sessions
from apps.paie import decomptes, prets
from apps.referentiels.edition import as_drf_errors
from apps.social import bons, exclusions, factures

from . import circuit, services
from .models import EN_COURS, RESERVEES_AU_SOCIAL, Decision, Operation, RegleApprobation
from .serializers import (
    OperationDetailSerializer,
    OperationSerializer,
    RegleApprobationSerializer,
    RejetSerializer,
)

LIEES = ("agent", "auteur__agent", "releve_absences", "releve_journaliers", "stage__stagiaire",
         "changement_stage__stage__stagiaire", "engagement_journalier__journalier",
         "changement_engagement__engagement__journalier", "cloture_paie__periode",
         "bascule_paie",
         "compte_bancaire__banque", "pret__banque", "changement_pret__pret__banque",
         "decompte_final", "bon_de_soins", "facture_soins",
               "exclusion_soins", "inscription_formation__session__formation",
               "inscription_formation__session__organisme", "plan_formation")  # fmt: skip
BOITES = ("a_valider", "mes_saisies", "suivi")
BOITE_INCONNUE = "Boîte inconnue : {valeur}. Valeurs possibles : a_valider, mes_saisies, suivi."
SUIVI_REFUSE = "Le suivi des validations est réservé à la Direction RH."


def a_valider(user, operations) -> list[Operation]:
    """The pending operations `user` may decide on now (D3, D8, D10); the circuit is
    computed once per author."""
    jour = timezone.localdate()
    cache: dict[tuple[int, str], set[int]] = {}
    found = []
    for operation in operations:
        if operation.auteur_id is None or operation.auteur_id == user.pk:
            continue
        key = (operation.auteur_id, operation.statut)
        if key not in cache:
            trouver = circuit.validateurs if operation.statut == "soumise" else circuit.approbateurs
            cache[key] = {u.pk for u in trouver(operation.auteur, jour)}
        if user.pk in cache[key]:
            found.append(operation)
    return found


def lisible(user, operation) -> bool:
    """An operation about care, for who opens Social, its author and who decides on it (care
    vouchers D20); the others, for every reader of this page."""
    return (
        operation.type_operation not in RESERVEES_AU_SOCIAL
        or user.has_perm(module_permission("social"))
        or operation.auteur_id == user.pk
        or services.peut_decider(operation, user)
    )


class OperationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [HasModuleAccess("agents")]

    def get_object(self):
        operation = super().get_object()
        if not lisible(self.request.user, operation):
            raise NotFound  # as if it did not exist
        return operation

    def get_queryset(self):
        rejets = Decision.objects.filter(resultat=Decision.Resultat.REJETEE).order_by(
            "date_creation", "id"
        )
        queryset = Operation.objects.select_related(*LIEES).prefetch_related(
            Prefetch("decisions", queryset=rejets)
        )
        if self.action == "retrieve":
            decisions = Decision.objects.select_related("cree_par__agent").order_by(
                "date_creation", "id"
            )
            queryset = Operation.objects.select_related(*LIEES).prefetch_related(
                Prefetch("decisions", queryset=decisions)
            )
        return queryset

    def get_serializer_class(self):
        return OperationDetailSerializer if self.action == "retrieve" else OperationSerializer

    def boite(self) -> str:
        boite = self.request.query_params.get("boite") or "a_valider"
        if boite not in BOITES:
            raise serializers.ValidationError({"boite": [BOITE_INCONNUE.format(valeur=boite)]})
        if boite == "suivi" and not self.request.user.has_perm("validations.suivre_operations"):
            raise PermissionDenied(SUIVI_REFUSE)
        return boite

    def contexte(self, operations) -> dict:
        user, jour = self.request.user, timezone.localdate()
        auteurs = {op.auteur_id: op.auteur for op in operations if op.auteur_id}
        lisibles = [op for op in operations if lisible(user, op)]
        return {
            **self.get_serializer_context(),
            "decideurs": {op.pk for op in a_valider(user, [o for o in operations
                                                         if o.statut in EN_COURS])},
            # A bank account, for the pay profiles only (bank transfer D7).
            "comptes": pour_validations(operations)
            if user.has_perm(module_permission("paie"))
            else {},
            # A loan or its change, for the same ones (advances and loans D19).
            "prets": prets.pour_validations(operations)
            if user.has_perm(module_permission("paie"))
            else {},
            # A final settlement, for the same ones (final settlement D20).
            "decomptes": decomptes.pour_validations(operations)
            if user.has_perm(module_permission("paie"))
            else {},
            # An emergency's voucher (care vouchers D20).
            "bons": bons.pour_validations(lisibles),
            # A provider's invoice, for the same ones (dispute statement D9).
            "factures": factures.pour_validations(lisibles),
            "exclusions": exclusions.pour_validations(lisibles),
            "inscriptions": sessions.pour_validations(operations),
            "plans": plans.pour_validations(operations)
            if user.has_perm(module_permission("formation"))
            else {},
            "postes": {pk: circuit.poste(auteur, jour) for pk, auteur in auteurs.items()},
            "problemes": {
                op.pk: [p for check in services.verifications for p in check(op)]
                for op in operations
                if op.statut != "validee"
            },
        }  # fmt: skip

    def list(self, request, *args, **kwargs):
        boite = self.boite()
        queryset = self.get_queryset()
        if boite == "mes_saisies":
            operations = list(queryset.filter(auteur=request.user))
        elif boite == "suivi":
            pending = queryset.filter(statut__in=EN_COURS).order_by("date_modification")
            operations = [op for op in pending if lisible(request.user, op)]
        else:
            pending = queryset.filter(statut__in=EN_COURS).order_by("date_modification")
            operations = a_valider(request.user, list(pending))
        serializer = OperationSerializer(operations, many=True, context=self.contexte(operations))
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        operation = self.get_object()
        serializer = OperationDetailSerializer(operation, context=self.contexte([operation]))
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def compteur(self, request):
        pending = self.get_queryset().filter(statut__in=EN_COURS)
        return Response({"a_valider": len(a_valider(request.user, list(pending)))})

    def agir(self, request, faire, *args):
        operation = self.get_object()
        try:
            operation = faire(operation, request_author(request), *args)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        operation = self.get_queryset().get(pk=operation.pk)
        return Response(OperationSerializer(operation, context=self.contexte([operation])).data)

    @action(detail=True, methods=["post"])
    def soumettre(self, request, pk=None):
        return self.agir(request, services.soumettre)

    @action(detail=True, methods=["post"])
    def valider(self, request, pk=None):
        return self.agir(request, services.valider)

    @action(detail=True, methods=["post"])
    def rejeter(self, request, pk=None):
        data = RejetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self.agir(request, services.rejeter, data.validated_data["motif"])


class ReglePermission(BasePermission):
    message = "Seule la Direction RH modifie les règles d'approbation."

    def has_permission(self, request, view):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return request.user.has_perm("validations.change_regleapprobation")


class RegleApprobationViewSet(
    mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    """The approval rule of each kind of operation (D9): read with the Agents module,
    changed by the Direction RH."""

    permission_classes = [HasModuleAccess("agents"), ReglePermission]
    serializer_class = RegleApprobationSerializer
    queryset = RegleApprobation.objects.all()
    http_method_names = ["get", "patch", "head", "options"]

    def perform_update(self, serializer):
        serializer.save(modifie_par=request_author(self.request))
