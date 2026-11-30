"""Adding and correcting an agent's dependants (wife D9, D10; children D11, D12).

POST  /api/agents/<agent>/conjoint/        add the wife; opens her Mariage operation
PATCH /api/agents/<agent>/conjoint/<id>/   correct her while a draft or rejected
POST  /api/agents/<agent>/enfants/         add a child; opens its Naissance operation
PATCH /api/agents/<agent>/enfants/<id>/    correct it while a draft or rejected
POST  /api/agents/<agent>/fins-dependance/        end a dependant's status
PATCH /api/agents/<agent>/fins-dependance/<id>/   correct the end while a draft or rejected

Administration du personnel and its chef de service write; dependants are read
with the agent detail.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Model
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.models import MODIFIABLES

from .models import Agent, Conjoint, Enfant, FinDependance
from .serializers import ConjointSerializer, EnfantSerializer, operation_json
from .validation import ouvrir_operation


class DependantPermission(BasePermission):
    def has_permission(self, request, view):
        self.message = view.refus
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            return False
        model = view.model._meta.model_name
        action = "add" if request.method == "POST" else "change"
        return user.has_perm(f"agents.{action}_{model}")


class DependantViewSet(viewsets.ViewSet):
    """One kind of dependant: its model, its writable fields, its read serializer."""

    permission_classes = [DependantPermission]
    model: type[Model]
    writable: list[str]
    read_serializer: type[serializers.ModelSerializer]
    refus: str
    en_validation: str

    def agent(self) -> Agent:
        return get_object_or_404(Agent, pk=self.kwargs["agent_pk"])

    def write_serializer(self, *args, **kwargs) -> serializers.ModelSerializer:
        # The model's rules decide, with their French messages: no DRF unique validators.
        extra = {name: {"validators": []} for name in self.writable}
        meta = type("Meta", (), {"model": self.model, "fields": self.writable,
                                 "extra_kwargs": extra})  # fmt: skip
        cls = type("WriteSerializer", (serializers.ModelSerializer,), {"Meta": meta})
        return cls(*args, **kwargs)

    def json(self, row) -> dict:
        return {**self.read_serializer(row).data, "operation": operation_json(row)}

    def enregistrer(self, row, data: dict) -> None:
        for name, value in data.items():
            setattr(row, name, value)
        try:
            row.full_clean()
            row.save()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = self.write_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        with transaction.atomic():
            row = self.model(agent=agent, cree_par=author, modifie_par=author)
            self.enregistrer(row, data.validated_data)
            ouvrir_operation(row, author)
        row = self.model.objects.select_related("operation").get(pk=row.pk)
        return Response(self.json(row), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        row = get_object_or_404(
            self.model.objects.select_related("operation", "agent"), pk=pk, agent_id=agent_pk
        )
        if row.operation_id is None or row.operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [self.en_validation]})
        data = self.write_serializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        row.modifie_par = request_author(request)
        self.enregistrer(row, data.validated_data)
        return Response(self.json(row))


class ConjointViewSet(DependantViewSet):
    model = Conjoint
    writable = ["nom", "postnom", "prenom", "date_naissance", "lieu_naissance", "date_mariage"]
    read_serializer = ConjointSerializer
    refus = "Vous ne pouvez pas enregistrer l'épouse d'un agent."
    en_validation = (
        "Cette épouse est en cours de validation ou validée : elle ne se corrige plus ici."
    )


class EnfantViewSet(DependantViewSet):
    model = Enfant
    writable = ["nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance"]
    read_serializer = EnfantSerializer
    refus = "Vous ne pouvez pas enregistrer l'enfant d'un agent."
    en_validation = "Cet enfant est en cours de validation ou validé : il ne se corrige plus ici."


class FinDependanceReadSerializer(serializers.ModelSerializer):
    motif_libelle = serializers.CharField(source="get_motif_display", read_only=True)

    class Meta:
        model = FinDependance
        fields = ["id", "conjoint", "enfant", "motif", "motif_libelle", "date_fin"]


class FinDependanceViewSet(DependantViewSet):
    model = FinDependance
    writable = ["conjoint", "enfant", "motif", "date_fin"]
    read_serializer = FinDependanceReadSerializer
    refus = "Vous ne pouvez pas enregistrer la fin de la qualité de dépendant."
    en_validation = (
        "Cette fin de qualité de dépendant est en cours de validation ou validée : elle ne se "
        "corrige plus ici."
    )
