"""Overtime (overtime D10 to D14, D18).

GET   /api/agents/heures-sup/                         every entry, filtered and paginated
POST  /api/agents/heures-sup/                         the same work for several `agents`, with
                                                      the signed authorisation in `fichier`;
                                                      saved and submitted together, or
                                                      {agents: [{agent, nom, erreurs}]}
POST  /api/agents/heures-sup/apercu/                  the split by band before saving, and the
                                                      agents who pass the monthly ceiling
GET   /api/agents/<agent>/heures-sup/                 the agent's entries and month's total
PATCH /api/agents/<agent>/heures-sup/<id>/            correct a draft or rejected entry
POST  /api/agents/<agent>/heures-sup/<id>/annulation/ cancel a validated one, with a reason

Whoever reads agent files reads; add_heuressup enters, change_heuressup corrects and cancels.
The document comes only with the right to read its type. Submitting again, validating and
rejecting go through /api/validations/.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.models import ParametreManquant, UniteOrganisationnelle
from apps.validations.models import EN_COURS, MODIFIABLES, StatutOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import heures_sup
from .absence_views import AbsencePagination, drf
from .conge_views import PlanningSerializer
from .heures_sup import Calendrier
from .jours_paie import fin_du_mois
from .models import VALIDEE, Affectation, Agent, HeuresSup, StatutAbsence
from .recherche import TAILLE_MAX, sans_accents, sous_unites
from .serializers import derniers_motifs, operation_json

REFUS = "Vous ne pouvez pas enregistrer d'heures supplémentaires."
REFUS_LECTURE = "Vous ne pouvez pas consulter les heures supplémentaires."
EN_VALIDATION = "Ces heures sont en cours de validation ou validées : elles ne se corrigent plus."
AGENT_EN_DOUBLE = "Un agent figure deux fois."
AGENTS_MAX = 100
CHAMPS = ["date", "heure_debut", "heure_fin", "travail", "date_autorisation", "autorise_par"]
LIEES = ("agent", "operation", "document__type_document", "annule_par__agent")


class HeuresSupPermission(BasePermission):
    """D18."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = REFUS_LECTURE
            return False
        if request.method == "GET":
            return True
        self.message = REFUS
        droit = "change" if "agent_pk" in view.kwargs else "add"
        return user.has_perm(f"agents.{droit}_heuressup")


class ParametreManquantMixin:
    """The night period closed without a successor: a 400 that says so."""

    def handle_exception(self, exc):
        if isinstance(exc, ParametreManquant):
            exc = serializers.ValidationError({"non_field_errors": [str(exc)]})
        return super().handle_exception(exc)


class HeuresWriteSerializer(serializers.ModelSerializer):
    fichier = serializers.FileField(required=False, allow_null=True, allow_empty_file=True)

    class Meta:
        model = HeuresSup
        fields = [*CHAMPS, "fichier"]


class SaisieSerializer(HeuresWriteSerializer):
    agents = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all()),
        allow_empty=False,
        max_length=AGENTS_MAX,
    )

    class Meta(HeuresWriteSerializer.Meta):
        fields = [*HeuresWriteSerializer.Meta.fields, "agents"]

    def validate_agents(self, value: list[Agent]) -> list[Agent]:
        if len({agent.pk for agent in value}) != len(value):
            raise serializers.ValidationError(AGENT_EN_DOUBLE)
        return value


class ApercuSerializer(serializers.Serializer):
    date = serializers.DateField()
    heure_debut = serializers.TimeField()
    heure_fin = serializers.TimeField()
    agents = serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all(), many=True)
    # The entry being corrected, left out of its agent's total.
    heures = serializers.IntegerField(required=False, allow_null=True)


def document_json(row: HeuresSup, user) -> dict | None:
    document = row.document
    if document is None or not document.type_document.lisible_par(user):
        return None
    return {"id": document.pk, "nom": document.nom_original, "retire": document.retire}


def heures_json(row: HeuresSup, calendrier: Calendrier, user, motifs=None) -> dict:
    return {
        "id": row.pk,
        "agent": row.agent_id,
        "matricule": row.agent.matricule,
        "agent_nom": nom_agent(row.agent),
        "date": row.date,
        "heure_debut": f"{row.heure_debut:%H:%M}",
        "heure_fin": f"{row.heure_fin:%H:%M}",
        "lendemain": row.fin.date() > row.date,
        "minutes": row.minutes,
        "tranches": calendrier.tranches(row),
        "travail": row.travail,
        "date_autorisation": row.date_autorisation,
        "autorise_par": row.autorise_par,
        "document": document_json(row, user),
        "statut": row.statut,
        "statut_libelle": StatutAbsence(row.statut).label,
        "date_annulation": row.date_annulation,
        "motif_annulation": row.motif_annulation,
        "annule_par_nom": nom_utilisateur(row.annule_par),
        "operation": operation_json(row, motifs),
    }


def liste_json(rows: list[HeuresSup], user) -> list[dict]:
    calendrier = Calendrier.pour(rows)
    motifs = derniers_motifs([row.operation_id for row in rows])
    return [heures_json(row, calendrier, user, motifs) for row in rows]


def fiche_json(agent: Agent, user) -> dict:
    """D14: the agent's entries, newest first, and the current month's total."""
    mois = timezone.localdate().replace(day=1)
    rows = list(HeuresSup.objects.filter(agent=agent).select_related(*LIEES))
    return {
        "mois": mois.strftime("%Y-%m"),
        "validees": heures_sup.total_du_mois(agent.pk, mois, [StatutOperation.VALIDEE]),
        "en_attente": heures_sup.total_du_mois(agent.pk, mois, EN_COURS),
        "plafond": heures_sup.plafond(mois),
        "heures": liste_json(rows, user),
    }


class HeuresSupViewSet(ParametreManquantMixin, viewsets.ViewSet):
    """One agent's overtime."""

    permission_classes = [HeuresSupPermission]

    def row(self) -> HeuresSup:
        return get_object_or_404(HeuresSup.objects.select_related(*LIEES), pk=self.kwargs["pk"],
                                 agent_id=self.kwargs["agent_pk"])  # fmt: skip

    def one(self) -> Response:
        return Response(liste_json([self.row()], self.request.user)[0])

    def list(self, request, agent_pk=None):
        return Response(fiche_json(get_object_or_404(Agent, pk=agent_pk), request.user))

    def partial_update(self, request, agent_pk=None, pk=None):
        row = self.row()
        if row.operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [EN_VALIDATION]})
        data = HeuresWriteSerializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        fichier = values.pop("fichier", None)
        try:
            heures_sup.corriger(row, values, fichier, request_author(request))
        except DjangoValidationError as error:
            raise drf(error) from error
        return self.one()

    def annulation(self, request, agent_pk=None, pk=None):
        try:
            heures_sup.annuler(self.row(), request.data.get("motif_annulation", ""),
                               request_author(request))  # fmt: skip
        except DjangoValidationError as error:
            raise drf(error) from error
        return self.one()


class FiltreSerializer(PlanningSerializer):
    """The filters of the page (D12): month, service, agent and status."""

    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    statut = serializers.ChoiceField(choices=StatutAbsence.choices, required=False)
    taille = serializers.IntegerField(required=False, min_value=1, max_value=TAILLE_MAX)


class HeuresSupListeViewSet(ParametreManquantMixin, viewsets.ViewSet):
    """Every entry, newest first (D12), and the entry for several agents (D13). The month is
    the one the work starts in; the service, the agent's that day, units below included."""

    permission_classes = [HeuresSupPermission]

    def list(self, request):
        params = FiltreSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        filtres = params.validated_data
        affectation = (
            Affectation.objects.filter(VALIDEE)
            .filter(agent=OuterRef("agent_id"), date_effet__lte=OuterRef("date"))
            .order_by("-date_effet")
        )
        rows = (
            HeuresSup.objects.with_statut()
            .select_related(*LIEES)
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
        if filtres.get("mois"):
            rows = rows.filter(date__gte=filtres["mois"], date__lte=fin_du_mois(filtres["mois"]))
        if filtres.get("unite"):
            rows = rows.filter(unite_id_au__in=sous_unites(filtres["unite"].pk))
        if filtres.get("statut"):
            rows = rows.filter(statut=filtres["statut"])
        paginator = AbsencePagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        data = liste_json(page, request.user)
        for ligne, row in zip(data, page, strict=True):
            ligne["unite_nom"] = row.unite_nom
        return paginator.get_paginated_response(data)

    def create(self, request):
        data = SaisieSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        agents, fichier = values.pop("agents"), values.pop("fichier", None)
        try:
            rows = heures_sup.enregistrer(agents, values, fichier, request_author(request))
        except heures_sup.AgentsRefuses as error:
            return Response({"agents": error.agents}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response({"heures": len(rows)}, status=status.HTTP_201_CREATED)


class ApercuHeuresView(ParametreManquantMixin, APIView):
    """D13: nothing is saved."""

    permission_classes = [HeuresSupPermission]

    def post(self, request):
        data = ApercuSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        agents, heures = values.pop("agents"), values.pop("heures", None)
        modele = HeuresSup(**values)
        errors: dict[str, list[str]] = {}
        modele.check_saisie(errors)
        if errors:
            raise serializers.ValidationError(errors)
        alertes = []
        for agent in agents:
            motif = heures_sup.au_dela(HeuresSup(pk=heures, agent=agent, **values))
            if motif:
                alertes.append({"agent": agent.pk, "nom": nom_agent(agent), "motif": motif})
        return Response({
            "minutes": modele.minutes,
            "lendemain": modele.fin.date() > modele.date,
            "tranches": Calendrier.pour([modele]).tranches(modele),
            "au_dela": alertes,
        })  # fmt: skip
