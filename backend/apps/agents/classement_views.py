"""Promotions and échelon advancements entered by Gestion de carrière (promotions D12
to D14).

GET   /api/agents/<agent>/classements/        the classification history, newest first
POST  /api/agents/<agent>/classements/        a promotion or an advancement; opens its
                                              operation, whose type follows the kind
PATCH /api/agents/<agent>/classements/<id>/   correct it while a draft or rejected

Every profile that reads the agent record reads the history; Gestion de carrière
writes.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.validations.models import CHANGEMENTS_CLASSEMENT, MODIFIABLES, StatutOperation

from .dependant_views import DependantPermission, DependantViewSet
from .models import Classement, meme_grade
from .serializers import (
    CLASSEMENT_FIELDS,
    ClassementActuelSerializer,
    derniers_motifs,
    operation_json,
)
from .validation import ajuster_type, ouvrir_operation

EN_VALIDATION = (
    "Ce changement de classement est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_UN_CHANGEMENT = "Seuls une promotion ou un avancement d'échelon se corrigent ici."


class ClassementPermission(DependantPermission):
    def has_permission(self, request, view):
        if request.method == "GET":
            self.message = view.refus
            user = request.user
            return bool(
                user and user.is_authenticated and user.has_perm(module_permission("agents"))
            )
        return super().has_permission(request, view)


class ClassementHistoriqueSerializer(ClassementActuelSerializer):
    class Meta(ClassementActuelSerializer.Meta):
        fields = CLASSEMENT_FIELDS


def resume(row: Classement | None) -> dict | None:
    if row is None:
        return None
    grade = row.echelon.grade
    return {"id": row.pk, "echelon": row.echelon_id, "grade": grade.pk, "grade_code": grade.code,
            "grade_nom": grade.nom,
            "echelon_numero": row.echelon.numero, "date_effet": row.date_effet}  # fmt: skip


def historique(rows: list[Classement]) -> list[dict]:
    """Each row with the one it follows and its kind (promotions D1, D2, D14): the
    previous row is the latest earlier one that is not rejected, as for the rules."""
    rows = sorted(rows, key=lambda row: row.date_effet)
    motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
    result = []
    for i, row in enumerate(rows):
        precedent = next(
            (
                other
                for other in reversed(rows[:i])
                if not (other.operation_id and other.operation.statut == StatutOperation.REJETEE)
            ),
            None,
        )
        if precedent is None:
            genre = None
        elif not meme_grade(precedent.echelon, row.echelon):
            genre = "promotion"
        else:
            genre = "avancement"
        result.append({
            **ClassementHistoriqueSerializer(row).data,
            "precedent": resume(precedent),
            "genre": genre,
            "operation": operation_json(row, motifs),
        })  # fmt: skip
    return list(reversed(result))


class ClassementViewSet(DependantViewSet):
    model = Classement
    permission_classes = [ClassementPermission]
    writable = ["echelon", "date_effet", "reference_decision", "date_decision"]
    read_serializer = ClassementHistoriqueSerializer
    refus = "Vous ne pouvez pas enregistrer de changement de classement."
    en_validation = EN_VALIDATION

    def rows(self, agent_pk):
        return Classement.objects.filter(agent_id=agent_pk).select_related(
            "echelon__grade__categorie", "operation"
        )

    def json(self, row) -> dict:
        return next(
            item for item in historique(list(self.rows(row.agent_id))) if item["id"] == row.pk
        )

    def list(self, request, agent_pk=None):
        agent = self.agent()
        return Response(historique(list(self.rows(agent.pk))))

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = self.write_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        with transaction.atomic():
            row = Classement(agent=agent, cree_par=author, modifie_par=author)
            row.circuit = True  # promotions D3 to D7
            self.enregistrer(row, data.validated_data)
            ouvrir_operation(row, author)
        return Response(self.json(row), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        row = get_object_or_404(
            Classement.objects.select_related("operation", "agent"), pk=pk, agent_id=agent_pk
        )
        operation = row.operation
        if operation is None or operation.type_operation not in CHANGEMENTS_CLASSEMENT:
            raise serializers.ValidationError({"non_field_errors": [PAS_UN_CHANGEMENT]})
        if operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [self.en_validation]})
        data = self.write_serializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        row.modifie_par = author
        with transaction.atomic():
            self.enregistrer(row, data.validated_data)
            ajuster_type(row, author)  # promotions D8
        return Response(self.json(row))
