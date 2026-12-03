"""The alerts of the signed-in user (alert engine D17, D18). Read only."""

from datetime import timedelta

from django.contrib.contenttypes.prefetch import GenericPrefetch
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from . import registre
from .acces import LitDernierCalcul, RecoitAlertes, est_administrateur, types_recus
from .models import Alerte, EtatAlerte, ExecutionAlertes
from .serializers import AlerteSerializer, ExecutionSerializer, FiltreSerializer, TypeRecuSerializer

# Closed alerts are listed over the last 90 days (D17).
FENETRE_FERMEES = 90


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

    def get_queryset(self):
        filtre = FiltreSerializer(data=self.request.query_params)
        filtre.is_valid(raise_exception=True)
        etat = filtre.validated_data["etat"]
        queryset = (
            Alerte.objects.filter(type__in=types_recus(self.request.user))
            .select_related("type", "agent")
            .prefetch_related(GenericPrefetch("objet", registre.chargements()))
        )
        if "type" in filtre.validated_data:
            queryset = queryset.filter(type_id=filtre.validated_data["type"])
        if etat == EtatAlerte.OUVERTE:
            return queryset.filter(etat=etat).order_by("echeance", "-delai_jours", "id")
        depuis = timezone.localdate() - timedelta(days=FENETRE_FERMEES)
        etats = [EtatAlerte.ECHUE, EtatAlerte.RESOLUE] if etat == "fermees" else [etat]
        return queryset.filter(etat__in=etats, fermee_le__gte=depuis).order_by(
            "-fermee_le", "echeance", "id"
        )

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
