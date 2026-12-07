"""Annual leave (annual leave D9, D10, D13, D14).

GET   /api/agents/<agent>/conges/?annee=YYYY   one year of the agent's leave (default: this
                                               year): carry, earned, taken, pending, lost,
                                               balance, the year's leave, the opening balance
GET   /api/agents/<agent>/conges/apercu/?debut=&fin=[&absence=]
                                               a leave's working days against the balance
                                               on its first day (D11, D12, D15)
POST  /api/agents/<agent>/solde-conge/         record the opening balance, as a draft
PATCH /api/agents/<agent>/solde-conge/         correct it while a draft or rejected

Whoever reads agent files reads balances; Administration du personnel and its Chef de
service record the opening balance. It is submitted, validated and rejected through
/api/validations/.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.models import MODIFIABLES, Operation, TypeOperation

from . import conges
from .models import Agent, SoldeConge
from .serializers import operation_json
from .validation import _rattacher

REFUS = "Vous ne pouvez pas enregistrer de solde de congé."
REFUS_LECTURE = "Vous ne pouvez pas consulter les congés."
ANNEE_INVALIDE = "Une année de 2000 à 2100."
SOLDE_EN_VALIDATION = (
    "Ce solde initial est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_DE_SOLDE = "Cet agent n'a pas de solde initial."
PERIODE_INVERSEE = "Le dernier jour ne peut pas précéder le premier."


class CongePermission(BasePermission):
    """D13: readers of agent files read; add_soldeconge records, change_soldeconge corrects."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = REFUS_LECTURE
            return False
        if request.method == "GET":
            return True
        self.message = REFUS
        action = "add" if request.method == "POST" else "change"
        return user.has_perm(f"agents.{action}_soldeconge")


def solde_json(row: SoldeConge | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": row.pk,
        "annee": row.annee,
        "jours": float(row.jours),
        "motif": row.motif,
        "operation": operation_json(row),
    }


class CongesView(APIView):
    """D14: one year of the agent's leave."""

    permission_classes = [CongePermission]

    def get(self, request, agent_pk=None):
        get_object_or_404(Agent, pk=agent_pk)
        aujourdhui = timezone.localdate()
        try:
            annee = int(request.query_params.get("annee") or aujourdhui.year)
        except ValueError:
            annee = 0
        if not 2000 <= annee <= 2100:
            raise serializers.ValidationError({"annee": [ANNEE_INVALIDE]})
        agent = conges.agent_pour_conges(agent_pk)
        row = conges.annee_conge(agent, annee, aujourdhui)
        initial = SoldeConge.objects.filter(agent=agent).select_related("operation").first()
        historique = conges.historique(agent, aujourdhui)
        return Response({
            "annee": annee,
            "aujourdhui": aujourdhui.isoformat(),
            "conge": row.as_dict() if row else None,
            "premiere_annee": historique[0].annee if historique else None,
            "solde_initial": solde_json(initial),
        })  # fmt: skip


class ApercuSerializer(serializers.Serializer):
    debut = serializers.DateField(error_messages={"required": "Indiquez le premier jour."})
    fin = serializers.DateField(error_messages={"required": "Indiquez le dernier jour."})
    absence = serializers.IntegerField(required=False)

    def validate(self, attrs):
        if attrs["fin"] < attrs["debut"]:
            raise serializers.ValidationError({"fin": [PERIODE_INVERSEE]})
        return attrs


class ApercuCongeView(APIView):
    """D12, D15: what the absence dialog shows under the dates of a leave."""

    permission_classes = [CongePermission]

    def get(self, request, agent_pk=None):
        get_object_or_404(Agent, pk=agent_pk)
        data = ApercuSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        agent = conges.agent_pour_conges(agent_pk)
        resultat = conges.apercu(agent, values["debut"], values["fin"], values.get("absence"))
        return Response(resultat.as_dict())


class SoldeCongeSerializer(serializers.ModelSerializer):
    class Meta:
        model = SoldeConge
        fields = ["annee", "jours", "motif"]


class SoldeCongeView(APIView):
    """D10: the opening balance, as a draft in the circuit."""

    permission_classes = [CongePermission]

    def enregistrer(self, row: SoldeConge, data: dict, auteur) -> None:
        for name, value in data.items():
            setattr(row, name, value)
        row.modifie_par = auteur
        try:
            row.full_clean()
            row.save()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    @transaction.atomic
    def post(self, request, agent_pk=None):
        agent = get_object_or_404(Agent, pk=agent_pk)
        data = SoldeCongeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        auteur = request_author(request)
        row = SoldeConge(agent=agent, cree_par=auteur)
        self.enregistrer(row, data.validated_data, auteur)
        operation = Operation.objects.create(
            type_operation=TypeOperation.SOLDE_CONGE, agent=agent, auteur=auteur,
            cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        _rattacher(row, operation, auteur)
        row = SoldeConge.objects.select_related("operation").get(pk=row.pk)
        return Response(solde_json(row), status=status.HTTP_201_CREATED)

    @transaction.atomic
    def patch(self, request, agent_pk=None):
        row = (
            SoldeConge.objects.select_for_update(of=("self",))
            .select_related("operation")
            .filter(agent_id=agent_pk)
            .first()
        )
        if row is None:
            raise serializers.ValidationError({"non_field_errors": [PAS_DE_SOLDE]})
        if row.operation_id is None or row.operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [SOLDE_EN_VALIDATION]})
        data = SoldeCongeSerializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        self.enregistrer(row, data.validated_data, request_author(request))
        row = SoldeConge.objects.select_related("operation").get(pk=row.pk)
        return Response(solde_json(row))
