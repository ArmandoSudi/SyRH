"""The pay items API (pay items D10, D11): read by whoever opens Paie, written by
Rémunération and its chef through the reference lists' edition (create, correct, replace at a
date, close)."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.agents.conge_views import PlanningSerializer
from apps.core.mixins import request_author
from apps.referentiels.edition import EditionMixin, ModelPermission, as_drf_errors
from apps.referentiels.views import PeriodeMixin

from . import baremes, double_paie, periodes
from .models import Bareme, NatureRubrique, PaieOfficielle, PeriodePaie, RubriquePaie
from .serializers import (
    BaremeSerializer,
    PeriodePaieDetailSerializer,
    PeriodePaieSerializer,
    RubriquePaieSerializer,
)
from .variables import mois_transmis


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

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "paye": baremes.dernier_mois_paye()}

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


class MoisSerializer(PlanningSerializer):
    mois = serializers.CharField(error_messages={"required": "Indiquez le mois."})
    unite = None


class PeriodePermission(ModelPermission):
    """Opening needs add, starting change, submitting its own right (pay period D12)."""

    message = "Vous ne pouvez pas modifier les périodes de paie."
    ACTIONS = {
        "demarrer": "paie.change_periodepaie",
        "soumettre": "paie.soumettre_cloture",
        "scolarite": "paie.change_periodepaie",  # family D14
    }

    def has_permission(self, request, view):
        droit = self.ACTIONS.get(view.action)
        if droit is None:
            return super().has_permission(request, view)
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return user.has_perm(module_permission("paie")) and user.has_perm(droit)


class PeriodePaieViewSet(viewsets.ReadOnlyModelViewSet):
    """The months of pay, newest first (pay period D10). POST opens one; demarrer/ starts its
    work and soumettre/ sends its closing to the circuit, which alone closes it. POST scolarite/
    pays the year's school bonus with the month, DELETE takes it off (family D6). Every answer to
    a write is the month with its decisions."""

    MODULE = "paie"
    permission_classes = [PeriodePermission]
    queryset = PeriodePaie.objects.select_related(
        "modifie_par__agent", "scolarite"
    ).prefetch_related(
        "clotures__operation__auteur__agent", "clotures__operation__decisions__cree_par__agent"
    )

    def get_serializer_class(self):
        return PeriodePaieSerializer if self.action == "list" else PeriodePaieDetailSerializer

    def get_serializer_context(self):
        mois = list(PeriodePaie.objects.prefetch_related("clotures__operation").order_by("mois"))
        precedentes = {p.pk: avant for avant, p in zip(mois, mois[1:], strict=False)}
        return {
            **super().get_serializer_context(),
            "precedentes": precedentes,
            "transmis": mois_transmis(),
            "double": double_paie.plage(),
            "officielles": set(PaieOfficielle.objects.values_list("periode_id", flat=True)),
        }

    def ecrire(self, faire, *args, code=status.HTTP_200_OK):
        try:
            periode = faire(*args, request_author(self.request))
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return Response(
            self.get_serializer(self.get_queryset().get(pk=periode.pk)).data, status=code
        )

    def create(self, request, *args, **kwargs):
        data = MoisSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self.ecrire(
            periodes.ouvrir, data.validated_data["mois"], code=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"])
    def demarrer(self, request, pk=None):
        return self.ecrire(periodes.demarrer, self.get_object())

    @action(detail=True, methods=["post"])
    def soumettre(self, request, pk=None):
        return self.ecrire(
            lambda periode, auteur: periodes.soumettre(periode, auteur).periode, self.get_object()
        )

    @action(detail=True, methods=["post", "delete"])
    def scolarite(self, request, pk=None):
        faire = (
            periodes.verser_scolarite if request.method == "POST" else periodes.retirer_scolarite
        )
        return self.ecrire(faire, self.get_object())
