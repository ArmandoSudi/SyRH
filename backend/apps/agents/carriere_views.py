"""Career changes entered by Gestion de carrière: promotions and échelon advancements
(promotions D12 to D14), transfers and function changes (transfers D13, D14).

GET   /api/agents/<agent>/classements/         the classification history, newest first
POST  /api/agents/<agent>/classements/         a promotion or an advancement; opens its
                                               operation, whose type follows the kind
PATCH /api/agents/<agent>/classements/<id>/    correct it while a draft or rejected
GET   /api/agents/<agent>/affectations/        the assignment history, newest first
POST  /api/agents/<agent>/affectations/        a transfer or a function change; opens its
                                               Mutation operation
PATCH /api/agents/<agent>/affectations/<id>/   correct it while a draft or rejected

Every profile that reads the agent record reads the histories; Gestion de carrière
writes.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.validations.models import (
    CHANGEMENTS_AFFECTATION,
    CHANGEMENTS_CLASSEMENT,
    MODIFIABLES,
    StatutOperation,
)

from .dependant_views import DependantPermission, DependantViewSet
from .models import Affectation, Classement, meme_grade
from .serializers import (
    AFFECTATION_FIELDS,
    CLASSEMENT_FIELDS,
    AffectationActuelleSerializer,
    ClassementActuelSerializer,
    derniers_motifs,
    operation_json,
)
from .validation import ajuster_type, ouvrir_operation

EN_VALIDATION = (
    "Ce changement de classement est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_UN_CHANGEMENT = "Seuls une promotion ou un avancement d'échelon se corrigent ici."
MUTATION_EN_VALIDATION = (
    "Cette mutation est en cours de validation ou validée : elle ne se corrige plus ici."
)
PAS_UNE_MUTATION = "Seules une mutation ou un changement de fonction se corrigent ici."


class CarrierePermission(DependantPermission):
    """Readers of the agent record read; the model's add and change rights write."""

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


class AffectationHistoriqueSerializer(AffectationActuelleSerializer):
    class Meta(AffectationActuelleSerializer.Meta):
        fields = AFFECTATION_FIELDS


def rejetee(row) -> bool:
    return bool(row.operation_id) and row.operation.statut == StatutOperation.REJETEE


class ChangementViewSet(DependantViewSet):
    """One career history: its rows, the summary of a previous row and a row's kind."""

    permission_classes = [CarrierePermission]
    select: tuple[str, ...]
    types: tuple[str, ...]
    pas_un_changement: str

    def resume(self, row) -> dict:
        raise NotImplementedError

    def genre(self, precedent, row) -> dict:
        raise NotImplementedError

    def apres_correction(self, row, author) -> None:
        """Hook after a correction is saved."""

    def rows(self, agent_pk):
        return self.model.objects.filter(agent_id=agent_pk).select_related(
            *self.select, "operation"
        )

    def historique(self, rows) -> list[dict]:
        """Each row with the one it follows and its kind: the previous row is the latest
        earlier one that is not rejected, as for the rules."""
        rows = sorted(rows, key=lambda row: row.date_effet)
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        result = []
        for i, row in enumerate(rows):
            precedent = next((o for o in reversed(rows[:i]) if not rejetee(o)), None)
            result.append({
                **self.read_serializer(row).data,
                "precedent": self.resume(precedent) if precedent else None,
                **self.genre(precedent, row),
                "operation": operation_json(row, motifs),
            })  # fmt: skip
        return list(reversed(result))

    def json(self, row) -> dict:
        return next(
            item for item in self.historique(list(self.rows(row.agent_id))) if item["id"] == row.pk
        )

    def list(self, request, agent_pk=None):
        agent = self.agent()
        return Response(self.historique(list(self.rows(agent.pk))))

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = self.write_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        with transaction.atomic():
            row = self.model(agent=agent, cree_par=author, modifie_par=author)
            row.circuit = True  # promotions D3 to D7, transfers D2 to D9
            self.enregistrer(row, data.validated_data)
            ouvrir_operation(row, author)
        return Response(self.json(row), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        row = get_object_or_404(
            self.model.objects.select_related("operation", "agent"), pk=pk, agent_id=agent_pk
        )
        operation = row.operation
        if operation is None or operation.type_operation not in self.types:
            raise serializers.ValidationError({"non_field_errors": [self.pas_un_changement]})
        if operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [self.en_validation]})
        data = self.write_serializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        row.modifie_par = author
        with transaction.atomic():
            self.enregistrer(row, data.validated_data)
            self.apres_correction(row, author)
        return Response(self.json(row))


class ClassementViewSet(ChangementViewSet):
    model = Classement
    writable = ["echelon", "date_effet", "reference_decision", "date_decision"]
    read_serializer = ClassementHistoriqueSerializer
    refus = "Vous ne pouvez pas enregistrer de changement de classement."
    en_validation = EN_VALIDATION
    pas_un_changement = PAS_UN_CHANGEMENT
    select = ("echelon__grade__categorie",)
    types = CHANGEMENTS_CLASSEMENT

    def resume(self, row) -> dict:
        grade = row.echelon.grade
        return {"id": row.pk, "echelon": row.echelon_id, "grade": grade.pk,
                "grade_code": grade.code, "grade_nom": grade.nom,
                "echelon_numero": row.echelon.numero, "date_effet": row.date_effet}  # fmt: skip

    def genre(self, precedent, row) -> dict:
        if precedent is None:
            return {"genre": None}
        return {
            "genre": "avancement" if meme_grade(precedent.echelon, row.echelon) else "promotion"
        }

    def apres_correction(self, row, author) -> None:
        ajuster_type(row, author)  # promotions D8


class AffectationViewSet(ChangementViewSet):
    model = Affectation
    writable = ["unite", "fonction", "date_effet", "reference_decision", "date_decision"]
    read_serializer = AffectationHistoriqueSerializer
    refus = "Vous ne pouvez pas enregistrer de mutation."
    en_validation = MUTATION_EN_VALIDATION
    pas_un_changement = PAS_UNE_MUTATION
    select = ("unite", "fonction")
    types = CHANGEMENTS_AFFECTATION

    def resume(self, row) -> dict:
        return {"id": row.pk, "unite": row.unite_id, "unite_code": row.unite.code,
                "unite_nom": row.unite.nom, "fonction": row.fonction_id,
                "fonction_nom": row.fonction.nom, "date_effet": row.date_effet}  # fmt: skip

    def genre(self, precedent, row) -> dict:
        if precedent is None:
            return {"genre": None, "genre_libelle": None}
        return {"genre": "mutation", "genre_libelle": row.genre_libelle(precedent)}
