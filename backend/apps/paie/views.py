"""The pay items API (pay items D10, D11): read by whoever opens Paie, written by
Rémunération and its chef through the reference lists' edition (create, correct, replace at a
date, close)."""

from rest_framework import serializers, viewsets

from apps.referentiels.edition import EditionMixin
from apps.referentiels.views import PeriodeMixin

from .models import NatureRubrique, RubriquePaie
from .serializers import RubriquePaieSerializer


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
