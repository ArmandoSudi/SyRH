"""The pay items API (pay items D10, D11): read by whoever opens Paie, written by
Rémunération and its chef through the reference lists' edition (create, correct, replace at a
date, close)."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.response import Response

from apps.core.mixins import request_author
from apps.referentiels.edition import EditionMixin, ModelPermission, as_drf_errors
from apps.referentiels.views import PeriodeMixin

from . import baremes
from .models import Bareme, NatureRubrique, RubriquePaie
from .serializers import BaremeSerializer, RubriquePaieSerializer


class FiltreNature(serializers.Serializer):
    nature = serializers.ChoiceField(choices=NatureRubrique.choices, required=False)


class RubriquePaieViewSet(EditionMixin, PeriodeMixin, viewsets.ReadOnlyModelViewSet):
    """Pay items open on ?date= (or all with ?toutes=1), by ?nature=, in payslip order."""

    MODULE = "paie"
    serializer_class = RubriquePaieSerializer
    queryset = RubriquePaie.objects.all()

    def open_on(self, queryset, day):
        return queryset.ouvertes(day)

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if self.action != "list":
            return queryset
        filtre = FiltreNature(data=self.request.query_params)
        filtre.is_valid(raise_exception=True)
        if nature := filtre.validated_data.get("nature"):
            queryset = queryset.filter(nature=nature)
        return queryset


class FiltreRubrique(serializers.Serializer):
    rubrique = serializers.IntegerField(required=False)


class BaremeViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    """Scale versions, newest first, of one ?rubrique= or all (pay scales D10, D11). POST
    creates a version and PATCH corrects one, each with all its lines, through
    apps.paie.baremes; nothing is deleted."""

    MODULE = "paie"
    permission_classes = [ModelPermission]
    serializer_class = BaremeSerializer
    queryset = Bareme.objects.select_related("rubrique").prefetch_related(
        "montants__grade", "tranches"
    )

    def filter_queryset(self, queryset):
        if self.action != "list":
            return queryset
        filtre = FiltreRubrique(data=self.request.query_params)
        filtre.is_valid(raise_exception=True)
        if rubrique := filtre.validated_data.get("rubrique"):
            queryset = queryset.filter(rubrique_id=rubrique)
        return queryset.order_by("rubrique__code", "-date_effet")

    def enregistrer(self, rubrique, bareme=None):
        date_effet = serializers.DateField(required=False, allow_null=True)
        try:
            jour = date_effet.run_validation(self.request.data.get("date_effet"))
        except serializers.ValidationError as error:
            raise serializers.ValidationError({"date_effet": error.detail}) from error
        data = {**self.request.data, "date_effet": jour}
        try:
            version = baremes.enregistrer(rubrique, data, request_author(self.request), bareme)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return self.get_queryset().get(pk=version.pk)

    def create(self, request, *args, **kwargs):
        rubrique = RubriquePaie.objects.filter(pk=request.data.get("rubrique")).first()
        if rubrique is None:
            raise serializers.ValidationError({"rubrique": ["Choisissez une rubrique."]})
        version = self.enregistrer(rubrique)
        return Response(self.get_serializer(version).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        bareme = self.get_object()
        version = self.enregistrer(bareme.rubrique, bareme)
        return Response(self.get_serializer(version).data)
