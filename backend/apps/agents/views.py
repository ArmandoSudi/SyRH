from django.db.models import Prefetch
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasModuleAccess
from apps.core.mixins import request_author
from apps.referentiels.models import ParametreManquant

from .dependants import echeances_enfants
from .engagement import (
    AnneeSerializer,
    DoublonsSerializer,
    EngagementPermission,
    EngagementSerializer,
    doublons,
    engager,
    matricule_suivant,
)
from .import_views import XLSX
from .models import (
    Affectation,
    Agent,
    Classement,
    CompteBancaire,
    Conjoint,
    Contrat,
    Enfant,
    Suspension,
)
from .recherche import AgentPagination, RechercheSerializer, rechercher
from .retraites import RetraitesSerializer, classeur, prevision
from .serializers import AgentDetailSerializer, AgentSerializer, ComptesBancairesSerializer


class EcheancesSerializer(serializers.Serializer):
    jours = serializers.IntegerField(min_value=1, max_value=366, default=90)


class AgentViewSet(viewsets.ReadOnlyModelViewSet):
    """Agents by name, read by every profile opening Agents (agent identity D13, D18).

    Read-only in this phase: the creation form of 2.9 adds writes, the list
    screen of 2.8 adds search and pagination. The detail adds the contact
    details (contact details D18), the hiring date and the contracts (contract D19)
    and both position histories (position history D19). The list and the detail
    show the assignment and classification in force today (D20), read from the
    prefetched histories: a fixed number of queries whatever the number of agents.

    The bank accounts are pay data: they have their own endpoint, read by the
    profiles opening Paie only, and never appear in the list or the detail
    (bank account D15, D18).
    """

    queryset = Agent.objects.all()
    permission_classes = [HasModuleAccess("agents"), EngagementPermission]
    pagination_class = AgentPagination

    def create(self, request, *args, **kwargs):
        """POST /api/agents/: hire an agent, all or nothing (agent creation form D1 to D5)."""
        data = EngagementSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        agent = engager(data.validated_data, request_author(request))
        detail = self.get_queryset_for_detail().get(pk=agent.pk)
        serializer = AgentDetailSerializer(detail, context=self.get_serializer_context())
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="matricule-suivant")
    def matricule_suivant(self, request):
        """GET /api/agents/matricule-suivant/?annee=YYYY (agent creation form D6)."""
        params = AnneeSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        return Response({"matricule": matricule_suivant(params.validated_data["annee"])})

    @action(detail=False, methods=["get"])
    def doublons(self, request):
        """GET /api/agents/doublons/?nom=&prenom=&date_naissance= (agent creation form D7)."""
        params = DoublonsSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        rows = doublons(params.validated_data)
        return Response(
            AgentSerializer(rows, many=True, context=self.get_serializer_context()).data
        )

    @action(detail=False, methods=["get"], url_path="echeances-enfants")
    def echeances_enfants(self, request):
        """GET /api/agents/echeances-enfants/?jours=90: the children who reach the age
        limit soon (end of dependant status D14)."""
        params = EcheancesSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        today = timezone.localdate()
        rows = echeances_enfants(today, params.validated_data["jours"])
        return Response([
            {"id": e.pk, "nom": e.nom, "postnom": e.postnom, "prenom": e.prenom,
             "sexe": e.sexe, "date_naissance": e.date_naissance, "date_limite": jour,
             "jours_restants": (jour - today).days,
             "agent": {"id": e.agent_id, "matricule": e.agent.matricule,
                       "nom": " ".join(p for p in (e.agent.nom, e.agent.postnom,
                                                   e.agent.prenom) if p)}}
            for e, jour in rows
        ])  # fmt: skip

    def _prevision(self, request):
        params = RetraitesSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        return prevision(timezone.localdate(), **params.validated_data)

    @action(detail=False, methods=["get"])
    def retraites(self, request):
        """GET /api/agents/retraites/?horizon=5&unite=&motif=: the retirement forecast,
        overdue agents first, then by year (retirement forecast D7 to D11, D14)."""
        try:
            return Response(self._prevision(request))
        except ParametreManquant as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="retraites/export")
    def retraites_export(self, request):
        """GET /api/agents/retraites/export/: the same forecast as an .xlsx (D13)."""
        try:
            data = self._prevision(request)
        except ParametreManquant as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        response = HttpResponse(classeur(data), content_type=XLSX)
        name = f"previsions-retraite-{data['date'].isoformat()}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response

    def get_queryset_for_detail(self):
        action, self.action = self.action, "retrieve"
        try:
            return self.get_queryset()
        finally:
            self.action = action

    def get_serializer_class(self):
        return AgentDetailSerializer if self.action == "retrieve" else AgentSerializer

    def recherche(self) -> dict:
        """The validated search parameters of the list (agent list D4, D10)."""
        if not hasattr(self, "_recherche"):
            params = RechercheSerializer(data=self.request.query_params)
            params.is_valid(raise_exception=True)
            self._recherche = params.validated_data
        return self._recherche

    def get_serializer_context(self):
        # The list reads positions and status on its ?date= (agent list D9).
        jour = self.recherche()["date"] if self.action == "list" else timezone.localdate()
        return {**super().get_serializer_context(), "aujourdhui": jour}

    def get_queryset(self):
        if self.action == "comptes_bancaires":
            comptes = CompteBancaire.objects.select_related("banque").order_by("date_effet")
            return Agent.objects.prefetch_related(Prefetch("comptes_bancaires", queryset=comptes))
        # Each row with its operation: only validated rows are in force (validation D14).
        affectations = Affectation.objects.select_related(
            "unite", "fonction", "operation"
        ).order_by("date_effet")
        classements = Classement.objects.select_related(
            "echelon__grade__categorie", "operation"
        ).order_by("date_effet")
        base = rechercher(self.recherche()) if self.action == "list" else super().get_queryset()
        queryset = base.prefetch_related(
            Prefetch("affectations", queryset=affectations),
            Prefetch("classements", queryset=classements),
        )
        if self.action != "retrieve":
            return queryset
        contrats = Contrat.objects.select_related("type_contrat", "operation").order_by(
            "date_debut"
        )
        conjoints = Conjoint.objects.select_related("operation", "fin__operation")
        # Seniority D2, D3: the suspensions with their type and reprise.
        suspensions = Suspension.objects.select_related(
            "type_suspension", "operation", "reprise__operation"
        )
        # Exit D8 and the forecast (retirement forecast D12): the exit read without a query.
        return queryset.select_related("coordonnees", "sortie__operation").prefetch_related(
            Prefetch("contrats", queryset=contrats),
            Prefetch("suspensions", queryset=suspensions),
            Prefetch("conjoints", queryset=conjoints),
            Prefetch(
                "enfants", queryset=Enfant.objects.select_related("operation", "fin__operation")
            ),
        )

    @action(
        detail=True,
        methods=["get"],
        url_path="comptes-bancaires",
        permission_classes=[HasModuleAccess("agents"), HasModuleAccess("paie")],
    )
    def comptes_bancaires(self, request, pk=None):
        """GET /api/agents/<id>/comptes-bancaires/ (bank account D18)."""
        serializer = ComptesBancairesSerializer(
            self.get_object(), context=self.get_serializer_context()
        )
        return Response(serializer.data)
