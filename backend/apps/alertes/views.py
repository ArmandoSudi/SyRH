"""The alerts of the signed-in user (alert engine D17, D18). Read only."""

from datetime import timedelta

from django.contrib.contenttypes.prefetch import GenericPrefetch
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from . import registre
from .acces import LitDernierCalcul, RecoitAlertes, est_administrateur, types_recus
from .models import Alerte, EtatAlerte, ExecutionAlertes, Vue
from .serializers import AlerteSerializer, ExecutionSerializer, FiltreSerializer, TypeRecuSerializer

# Closed alerts are listed over the last 90 days (D17).
FENETRE_FERMEES = 90
# The bell's panel lists the ten latest open alerts (notifications D5).
RECENTES = 10


class AlertePagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "taille"
    max_page_size = 200


class AlerteViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """GET /api/alertes/: the user's alerts, open ones soonest first; closed ones of the last
    90 days, most recently closed first. /types/ lists the types the user receives and
    /derniere-execution/ the last run of the engine."""

    permission_classes = [RecoitAlertes]
    serializer_class = AlerteSerializer
    pagination_class = AlertePagination

    def recues(self):
        """The alerts of the types the user receives, with `vue` for them (notifications D1)."""
        user = self.request.user
        return (
            Alerte.objects.filter(type__in=types_recus(user))
            .annotate(vue=Exists(Vue.objects.filter(alerte=OuterRef("pk"), utilisateur=user)))
            .select_related("type", "agent", "stagiaire")
            .prefetch_related(GenericPrefetch("objet", registre.chargements()))
        )

    def get_object(self):
        """Any alert the user receives, whatever its state; another answers 404 (D4)."""
        return get_object_or_404(self.recues(), pk=self.kwargs["pk"])

    def get_queryset(self):
        filtre = FiltreSerializer(data=self.request.query_params)
        filtre.is_valid(raise_exception=True)
        etat = filtre.validated_data["etat"]
        queryset = self.recues()
        if "type" in filtre.validated_data:
            queryset = queryset.filter(type_id=filtre.validated_data["type"])
        if etat == EtatAlerte.OUVERTE:
            return queryset.filter(etat=etat).order_by("echeance", "-delai_jours", "id")
        depuis = timezone.localdate() - timedelta(days=FENETRE_FERMEES)
        etats = [EtatAlerte.ECHUE, EtatAlerte.RESOLUE] if etat == "fermees" else [etat]
        return queryset.filter(etat__in=etats, fermee_le__gte=depuis).order_by(
            "-fermee_le", "echeance", "id"
        )

    @action(detail=True, methods=["post"])
    def vue(self, request, pk=None):
        """POST /api/alertes/{id}/vue/: seen by the user, once (D2)."""
        alerte = self.get_object()
        Vue.objects.get_or_create(alerte=alerte, utilisateur=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"], url_path="tout-vu")
    def tout_vu(self, request):
        """POST /api/alertes/tout-vu/: every alert the user receives, open or closed (D2)."""
        restantes = Alerte.objects.filter(type__in=types_recus(request.user)).exclude(
            vues__utilisateur=request.user
        )
        Vue.objects.bulk_create(
            [
                Vue(alerte_id=pk, utilisateur=request.user)
                for pk in restantes.values_list("pk", flat=True)
            ],
            ignore_conflicts=True,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False)
    def compte(self, request):
        """GET /api/alertes/compte/: the user's open alerts not seen yet (D3)."""
        nouvelles = self.recues().filter(etat=EtatAlerte.OUVERTE, vue=False).count()
        return Response({"nouvelles": nouvelles})

    @action(detail=False)
    def recentes(self, request):
        """GET /api/alertes/recentes/: the bell's panel, the ten latest open alerts, unseen
        first (D5)."""
        rows = (
            self.recues()
            .filter(etat=EtatAlerte.OUVERTE)
            .order_by("vue", "-ouverte_le", "echeance", "-delai_jours", "id")[:RECENTES]
        )
        return Response(AlerteSerializer(rows, many=True).data)

    @action(detail=False)
    def types(self, request):
        types = types_recus(request.user).order_by("nom")
        return Response(TypeRecuSerializer(types, many=True).data)

    @action(detail=False, url_path="derniere-execution", permission_classes=[LitDernierCalcul])
    def derniere_execution(self, request):
        execution = ExecutionAlertes.objects.first()
        if execution is None:
            return Response(None)
        context = {"administrateur": est_administrateur(request.user)}
        return Response(ExecutionSerializer(execution, context=context).data)
