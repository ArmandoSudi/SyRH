"""Absences (absences D9 to D17).

GET   /api/agents/<agent>/absences/                    the agent's absences, newest first,
                                                       with their pieces and operation
POST  /api/agents/<agent>/absences/                    record one, with `documents` (ids of
                                                       the agent's documents to attach)
PATCH /api/agents/<agent>/absences/<id>/               correct it while a draft or rejected
POST  /api/agents/<agent>/absences/<id>/annulation/    cancel a validated one, with a reason
POST  /api/agents/<agent>/absences/<id>/raccourci/     shorten a validated one (early return)
POST  /api/agents/<agent>/absences/<id>/naissance/     the birth date of a validated maternity
                                                       leave (maternity and sickness D5)
GET   /api/agents/absences/                            every absence, filtered and paginated

Whoever reads agent files reads absences; Administration du personnel and its Chef de
service write. The birth dates come only with view_naissance_absence (maternity and
sickness D6). Submitting, validating and rejecting go through /api/validations/.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import TypeAbsence, UniteOrganisationnelle
from apps.validations.models import MODIFIABLES

from . import absences
from .models import VALIDEE, Absence, Affectation, Agent, StatutAbsence
from .pieces import etat_pieces, etats_pieces_de
from .recherche import TAILLE_MAX, sans_accents, sous_unites
from .serializers import AbsenceSerializer, derniers_motifs, etat_json, operation_json

REFUS = "Vous ne pouvez pas enregistrer d'absence."
REFUS_LECTURE = "Vous ne pouvez pas consulter les absences."
EN_VALIDATION = "Cette absence est en cours de validation ou validée : elle ne se corrige plus ici."
NAISSANCES = ("naissance_prevue", "naissance")
WRITABLE = ["type", "date_debut", "date_fin", "motif", *NAISSANCES]
PERIODE_INVERSEE = "La fin de la période ne peut pas précéder son début."


class AbsencePermission(BasePermission):
    """D9, D10: readers of agent files read; add_absence creates, change_absence corrects,
    cancels and shortens."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = REFUS_LECTURE
            return False
        if request.method == "GET":
            return True
        self.message = REFUS
        action = "add" if view.action == "create" else "change"
        return user.has_perm(f"agents.{action}_absence")


class AbsenceWriteSerializer(serializers.ModelSerializer):
    documents = serializers.ListField(child=serializers.IntegerField(), required=False,
                                      default=list)  # fmt: skip

    class Meta:
        model = Absence
        fields = [*WRITABLE, "documents"]
        extra_kwargs = {
            **{name: {"validators": []} for name in WRITABLE},
            # Left out for a maternity leave, whose last day SyRH sets (D4); the model asks
            # for it otherwise.
            "date_fin": {"validators": [], "required": False, "allow_null": True},
        }


def pieces_json(etat, motifs=None) -> dict:
    data = etat_json(etat, motifs)
    keys = ("complet", "manquantes", "pieces", "autres", "autres_confidentielles")
    return {key: data[key] for key in keys}


def drf(error: DjangoValidationError) -> serializers.ValidationError:
    return serializers.ValidationError(as_drf_errors(error))


class AbsenceViewSet(viewsets.ViewSet):
    """One agent's absences."""

    permission_classes = [AbsencePermission]

    def agent(self) -> Agent:
        return get_object_or_404(Agent, pk=self.kwargs["agent_pk"])

    def row(self) -> Absence:
        return get_object_or_404(
            Absence.objects.select_related("operation", "type__type_document", "agent"),
            pk=self.kwargs["pk"],
            agent_id=self.kwargs["agent_pk"],
        )

    def json(self, row, etat, motifs=None) -> dict:
        naissances = {}
        if self.request.user.has_perm("agents.view_naissance_absence"):
            naissances = {name: getattr(row, name) for name in NAISSANCES}
        return {**AbsenceSerializer(row).data, **naissances,
                "operation": operation_json(row, motifs), **pieces_json(etat, motifs)}  # fmt: skip

    def one(self, row) -> dict:
        row = Absence.objects.select_related("operation", "type__type_document", "annule_par").get(
            pk=row.pk
        )
        return self.json(row, etat_pieces(row, self.request.user))

    def list(self, request, agent_pk=None):
        agent = self.agent()
        etats = {
            etat.evenement.objet.pk: etat
            for etat in etats_pieces_de(agent.pk, request.user)
            if etat.evenement.modele == "absence"
        }
        rows = list(
            Absence.objects.filter(agent=agent).select_related(
                "operation", "type__type_document", "annule_par"
            )
        )
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        return Response([self.json(row, etats[row.pk], motifs) for row in rows])

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = AbsenceWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        documents = values.pop("documents", [])
        try:
            row = absences.enregistrer(agent, values, documents, request_author(request))
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.one(row), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        row = self.row()
        if row.operation_id is None or row.operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [EN_VALIDATION]})
        data = AbsenceWriteSerializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        values.pop("documents", None)  # pieces change through the event's piece links
        for name, value in values.items():
            setattr(row, name, value)
        row.modifie_par = request_author(request)
        try:
            row.full_clean()
            row.save()
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.one(row))

    def annulation(self, request, agent_pk=None, pk=None):
        try:
            row = absences.annuler(self.row(), request.data.get("motif_annulation", ""),
                                   request_author(request))  # fmt: skip
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.one(row))

    def jour(self, name: str):
        """A date of the request, None when empty; an error under its name."""
        value = self.request.data.get(name)
        try:
            return serializers.DateField().to_internal_value(value) if value else None
        except serializers.ValidationError as error:
            raise serializers.ValidationError({name: error.detail}) from error

    def naissance(self, request, agent_pk=None, pk=None):
        jour = self.jour("naissance")
        try:
            row = absences.enregistrer_naissance(self.row(), jour, request_author(request))
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.one(row))

    def raccourci(self, request, agent_pk=None, pk=None):
        jour = self.jour("date_fin_reelle")
        try:
            row = absences.raccourcir(self.row(), jour, request_author(request))
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.one(row))


class FiltreSerializer(serializers.Serializer):
    """The filters of the « Absences » page (D17), each refused on its own name."""

    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    agent = serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all(), required=False)
    type = serializers.PrimaryKeyRelatedField(queryset=TypeAbsence.objects.all(), required=False)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    du = serializers.DateField(required=False)
    au = serializers.DateField(required=False)
    statut = serializers.ChoiceField(choices=StatutAbsence.choices, required=False)
    taille = serializers.IntegerField(required=False, min_value=1, max_value=TAILLE_MAX)

    def validate(self, attrs):
        if attrs.get("du") and attrs.get("au") and attrs["au"] < attrs["du"]:
            raise serializers.ValidationError({"au": [PERIODE_INVERSEE]})
        return attrs


class AbsencePagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "taille"
    max_page_size = TAILLE_MAX


class ListeSerializer(AbsenceSerializer):
    agent = serializers.IntegerField(source="agent_id", read_only=True)
    matricule = serializers.CharField(source="agent.matricule", read_only=True)
    agent_nom = serializers.SerializerMethodField()
    unite_nom = serializers.CharField(read_only=True, default=None)

    class Meta(AbsenceSerializer.Meta):
        fields = ["agent", "matricule", "agent_nom", "unite_nom", *AbsenceSerializer.Meta.fields]

    def get_agent_nom(self, row) -> str:
        agent = row.agent
        return " ".join(part for part in (agent.nom, agent.postnom, agent.prenom) if part)


class AbsenceListeViewSet(viewsets.ViewSet):
    """Every absence, newest first, filtered by agent, type, service, period and status
    (D17). The service is the agent's unit on the absence's first day, units below it
    included."""

    permission_classes = [AbsencePermission]

    def list(self, request):
        params = FiltreSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        filtres = params.validated_data
        affectation = (
            Affectation.objects.filter(VALIDEE)
            .filter(agent=OuterRef("agent_id"), date_effet__lte=OuterRef("date_debut"))
            .order_by("-date_effet")
        )
        rows = (
            Absence.objects.with_statut()
            .with_fin_effective()
            .select_related("agent", "type", "operation", "annule_par")
            .annotate(
                unite_id_au=Subquery(affectation.values("unite_id")[:1]),
                unite_nom=Subquery(affectation.values("unite__nom")[:1]),
            )
        )
        for word in sans_accents(filtres.get("q") or "").split():
            rows = rows.filter(
                Q(agent__matricule__icontains=word)
                | Q(agent__nom__unaccent__icontains=word)
                | Q(agent__postnom__unaccent__icontains=word)
                | Q(agent__prenom__unaccent__icontains=word)
            )
        if filtres.get("agent"):
            rows = rows.filter(agent=filtres["agent"])
        if filtres.get("type"):
            rows = rows.filter(type__code=filtres["type"].code)
        if filtres.get("unite"):
            rows = rows.filter(unite_id_au__in=sous_unites(filtres["unite"].pk))
        if filtres.get("du"):
            rows = rows.filter(fin_absence__gte=filtres["du"])
        if filtres.get("au"):
            rows = rows.filter(date_debut__lte=filtres["au"])
        if filtres.get("statut"):
            rows = rows.filter(statut=filtres["statut"])
        rows = rows.order_by("-date_debut", "-pk")
        paginator = AbsencePagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return paginator.get_paginated_response(ListeSerializer(page, many=True).data)
