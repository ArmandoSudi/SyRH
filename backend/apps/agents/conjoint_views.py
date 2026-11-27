"""Adding and correcting an agent's wife (wife D9, D10).

POST  /api/agents/<agent>/conjoint/        add her; opens her Mariage operation
PATCH /api/agents/<agent>/conjoint/<id>/   correct her while a draft or rejected

Administration du personnel and its chef de service write; the wife is read with
the agent detail.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.models import MODIFIABLES

from .models import Agent, Conjoint
from .serializers import ConjointSerializer, operation_json
from .validation import ouvrir_operation

EN_VALIDATION = "Cette épouse est en cours de validation ou validée : elle ne se corrige plus ici."
WRITABLE = ["nom", "postnom", "prenom", "date_naissance", "lieu_naissance", "date_mariage"]


class ConjointPermission(BasePermission):
    message = "Vous ne pouvez pas enregistrer l'épouse d'un agent."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            return False
        needed = "agents.add_conjoint" if request.method == "POST" else "agents.change_conjoint"
        return user.has_perm(needed)


class ConjointWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conjoint
        fields = WRITABLE


def conjoint_json(conjoint: Conjoint) -> dict:
    return {**ConjointSerializer(conjoint).data, "operation": operation_json(conjoint)}


class ConjointViewSet(viewsets.ViewSet):
    permission_classes = [ConjointPermission]

    def agent(self) -> Agent:
        return get_object_or_404(Agent, pk=self.kwargs["agent_pk"])

    def enregistrer(self, conjoint: Conjoint, data: dict) -> None:
        for name, value in data.items():
            setattr(conjoint, name, value)
        try:
            conjoint.full_clean()
            conjoint.save()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = ConjointWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        with transaction.atomic():
            conjoint = Conjoint(agent=agent, cree_par=author, modifie_par=author)
            self.enregistrer(conjoint, data.validated_data)
            ouvrir_operation(conjoint, author)
        conjoint = Conjoint.objects.select_related("operation").get(pk=conjoint.pk)
        return Response(conjoint_json(conjoint), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        conjoint = get_object_or_404(
            Conjoint.objects.select_related("operation", "agent"), pk=pk, agent_id=agent_pk
        )
        if conjoint.operation_id is None or conjoint.operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [EN_VALIDATION]})
        data = ConjointWriteSerializer(conjoint, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        conjoint.modifie_par = request_author(request)
        self.enregistrer(conjoint, data.validated_data)
        return Response(conjoint_json(conjoint))
