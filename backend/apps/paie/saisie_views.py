"""« Éléments du mois »: what Rémunération types for a month (typed items D12 to D19, D26, D29,
specs/2026-12-15-typed-items). Every write goes through apps.paie.saisies."""

from collections import defaultdict

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.agents.models import Agent
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.serializers import nom_agent

from . import saisies
from .models import MODES_SAISIS, PeriodePaie, RubriquePaie, SaisiePaie
from .periodes import blocage
from .views import MoisSerializer

VALEURS = ("montant", "quantite", "taux_unitaire", "motif")


class SaisiePermission(BasePermission):
    """Reading the entries has its own right, as typing them (D29)."""

    message = "Vous ne pouvez pas accéder aux éléments de paie du mois."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("paie"))):
            return False
        lecture = user.has_perm("paie.view_saisiepaie")
        if request.method in SAFE_METHODS:
            return lecture
        return lecture and user.has_perm("paie.saisir_elements")


class SaisiePaieSerializer(serializers.ModelSerializer):
    matricule = serializers.CharField(source="agent.matricule")
    agent_nom = serializers.SerializerMethodField()
    rubrique_code = serializers.CharField(source="rubrique.code")
    rubrique_libelle = serializers.CharField(source="rubrique.libelle")
    nature = serializers.CharField(source="rubrique.nature")
    mode_calcul = serializers.CharField(source="rubrique.mode_calcul")
    total = serializers.DecimalField(max_digits=17, decimal_places=2)

    class Meta:
        model = SaisiePaie
        fields = [
            "id", "agent", "matricule", "agent_nom", "rubrique", "rubrique_code",
            "rubrique_libelle", "nature", "mode_calcul", *VALEURS, "total",
        ]  # fmt: skip
        read_only_fields = fields

    def get_agent_nom(self, saisie) -> str:
        return nom_agent(saisie.agent)


class ChoixSerializer(MoisSerializer):
    """What the entry is for; the service checks the values."""

    rubrique = serializers.PrimaryKeyRelatedField(
        queryset=RubriquePaie.objects.all(),
        error_messages={
            "required": "Choisissez une rubrique.",
            "null": "Choisissez une rubrique.",
            "does_not_exist": "Cette rubrique n'existe pas.",
        },
    )
    agents = serializers.PrimaryKeyRelatedField(
        queryset=Agent.objects.all(),
        many=True,
        error_messages={"required": saisies.SANS_AGENT},
    )


class SaisiePaieViewSet(viewsets.GenericViewSet):
    """GET ?mois=YYYY-MM: the entries, the total of each item, the items that can be typed and why
    the month takes no change. POST types the same values for several agents, all or none; PATCH
    corrects an entry and DELETE removes it."""

    MODULE = "paie"
    permission_classes = [SaisiePermission]
    serializer_class = SaisiePaieSerializer
    queryset = SaisiePaie.objects.select_related("agent", "rubrique", "periode")

    def periode(self, mois) -> PeriodePaie:
        periode = (
            PeriodePaie.objects.prefetch_related("clotures__operation").filter(mois=mois).first()
        )
        if periode is None:
            raise Http404
        return periode

    def ecrire(self, faire):
        try:
            return faire()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def valeurs(self) -> dict:
        return {champ: self.request.data.get(champ) for champ in VALEURS}

    def list(self, request):
        filtre = MoisSerializer(data=request.query_params)
        filtre.is_valid(raise_exception=True)
        periode = self.periode(filtre.validated_data["mois"])
        lignes = list(
            self.get_queryset()
            .filter(periode=periode)
            .order_by("agent__nom", "agent__postnom", "agent__prenom", "agent_id",
                      "rubrique__ordre", "rubrique__code")
        )  # fmt: skip
        totaux: dict[int, list[SaisiePaie]] = defaultdict(list)
        for saisie in lignes:
            totaux[saisie.rubrique_id].append(saisie)
        return Response({
            "mois": periode.mois.strftime("%Y-%m"),
            "blocage": blocage(periode),
            "saisies": self.get_serializer(lignes, many=True).data,
            "totaux": [
                {
                    "code": r.code, "libelle": r.libelle, "nature": r.nature,
                    "saisies": len(totaux[r.pk]),
                    "montant": f"{sum(s.total for s in totaux[r.pk]):.2f}",
                }
                for r in RubriquePaie.objects.filter(pk__in=totaux)
            ],
            "rubriques": [
                {
                    "id": r.pk, "code": r.code, "libelle": r.libelle, "nature": r.nature,
                    "mode_calcul": r.mode_calcul,
                }
                for r in RubriquePaie.objects.ouvertes(periode.mois).filter(
                    mode_calcul__in=MODES_SAISIS
                )
            ],
        })  # fmt: skip

    def create(self, request):
        choix = ChoixSerializer(data=request.data)
        choix.is_valid(raise_exception=True)
        data = choix.validated_data
        periode = self.periode(data["mois"])
        faites = self.ecrire(
            lambda: saisies.enregistrer(
                periode, data["rubrique"], data["agents"], self.valeurs(), request_author(request)
            )
        )
        return Response({"saisies": len(faites)}, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        saisie = self.get_object()
        corrigee = self.ecrire(
            lambda: saisies.corriger(saisie, self.valeurs(), request_author(request))
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=corrigee.pk)).data)

    def destroy(self, request, pk=None):
        saisie = self.get_object()
        self.ecrire(lambda: saisies.retirer(saisie, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
