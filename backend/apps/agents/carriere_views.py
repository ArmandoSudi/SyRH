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
GET   /api/agents/<agent>/interims/            the interims the agent holds or in which
                                               they are replaced, newest first
POST  /api/agents/<agent>/interims/            an interim held by the agent; opens its
                                               Intérim operation
PATCH /api/agents/<agent>/interims/<id>/       correct it while a draft or rejected

Every profile that reads the agent record reads the histories; Gestion de carrière
writes.
"""

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.models import Fonction, NiveauHierarchique, fr
from apps.validations.models import (
    CHANGEMENTS_AFFECTATION,
    CHANGEMENTS_CLASSEMENT,
    INTERIMS,
    MODIFIABLES,
    StatutOperation,
)

from .dependant_views import DependantPermission, DependantViewSet
from .models import (
    INTERIM_NIVEAU,
    INTERIM_PROPRE_POSTE,
    Affectation,
    Classement,
    Interim,
    meme_grade,
    titulaire_du_poste,
    validee,
)
from .serializers import (
    AFFECTATION_FIELDS,
    CLASSEMENT_FIELDS,
    AffectationActuelleSerializer,
    ClassementActuelSerializer,
    InterimSerializer,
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
INTERIM_EN_VALIDATION = (
    "Cet intérim est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_UN_INTERIM = "Seul un intérim saisi dans le circuit de validation se corrige ici."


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


class InterimViewSet(ChangementViewSet):
    """Interims (interims D13, D14): the agent's own and those in which they are the
    replaced holder, each with its role and whether it is in force today."""

    model = Interim
    writable = ["unite", "fonction", "date_debut", "date_fin", "reference_decision",
                "date_decision"]  # fmt: skip
    read_serializer = InterimSerializer
    refus = "Vous ne pouvez pas enregistrer d'intérim."
    en_validation = INTERIM_EN_VALIDATION
    pas_un_changement = PAS_UN_INTERIM
    select = ("agent", "unite", "fonction", "titulaire_remplace")
    types = INTERIMS

    def rows(self, agent_pk):
        return (
            Interim.objects.filter(Q(agent_id=agent_pk) | Q(titulaire_remplace_id=agent_pk))
            .select_related(*self.select, "operation")
            .order_by("-date_debut", "-pk")
        )

    def historique(self, rows, agent_pk=None) -> list[dict]:
        jour = timezone.localdate()
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        return [
            {
                **self.read_serializer(row).data,
                "role": "assure" if row.agent_id == agent_pk else "remplace",
                "en_cours": validee(row) and row.date_debut <= jour <= row.date_fin,
                "operation": operation_json(row, motifs),
            }
            for row in rows
        ]

    def json(self, row) -> dict:
        row = self.rows(row.agent_id).get(pk=row.pk)
        return self.historique([row], row.agent_id)[0]

    def list(self, request, agent_pk=None):
        agent = self.agent()
        return Response(self.historique(list(self.rows(agent.pk)), agent.pk))

    def titulaire(self, request, agent_pk=None):
        """GET ?unite=&fonction=&date_debut=: the holder an interim of that post would
        replace, for the dialog (interims D3, D14). The rules are the model's, checked
        again on save."""
        agent = self.agent()
        params = request.query_params
        jour = parse_date(params.get("date_debut") or "")
        fonction = Fonction.objects.filter(pk=params.get("fonction") or None).first()
        unite = params.get("unite") or None
        if jour is None or fonction is None or unite is None:
            return Response({"titulaire": None, "message": None})
        niveau = fonction.niveau_hierarchique
        if niveau is None or niveau < NiveauHierarchique.CHEF_BUREAU:
            return Response({"titulaire": None, "message": INTERIM_NIVEAU})
        row = titulaire_du_poste(unite, fonction, jour)
        if row is None:
            return Response({"titulaire": None, "message": None})
        if row.agent_id == agent.pk:
            return Response(
                {"titulaire": None, "message": INTERIM_PROPRE_POSTE.format(jour=fr(jour))}
            )
        titulaire = row.agent
        return Response({
            "titulaire": {"id": titulaire.pk, "matricule": titulaire.matricule,
                          "nom": " ".join(p for p in (titulaire.nom, titulaire.postnom,
                                                       titulaire.prenom) if p)},
            "message": None,
        })  # fmt: skip
