"""The exclusions from medical cover (exclusions D3, D4).

GET  /api/social/exclusions/?q=&en_cours=oui
POST /api/social/exclusions/            agent, famille or conjoint or enfant, dates, motif
POST /api/social/exclusions/<id>/fin/   its last day
"""

from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.agents.models import Conjoint, Enfant
from apps.core.mixins import request_author
from apps.referentiels.edition import ModelPermission
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import exclusions
from .bons_views import CouvertureParams
from .models import UN_BENEFICIAIRE, Exclusion
from .tarifs_views import Services


class ExclusionSerializer(serializers.ModelSerializer):
    agent_nom = serializers.SerializerMethodField()
    matricule = serializers.CharField(source="agent.matricule")
    personne = serializers.SerializerMethodField()
    statut = serializers.CharField(source="operation.statut")
    statut_libelle = serializers.CharField(source="operation.get_statut_display")
    rejet = serializers.SerializerMethodField()
    en_cours = serializers.SerializerMethodField()
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = Exclusion
        fields = ["id", "agent", "agent_nom", "matricule", "famille", "personne", "date_debut",
                  "date_fin", "motif", "statut", "statut_libelle", "rejet", "en_cours",
                  "auteur"]  # fmt: skip

    def get_agent_nom(self, e) -> str:
        return nom_agent(e.agent)

    def get_personne(self, e) -> str:
        return exclusions.personne(e)

    def get_rejet(self, e) -> str | None:
        rejets = [d.motif for d in e.operation.decisions.all() if d.resultat == "rejetee"]
        return rejets[-1] if rejets else None

    def get_en_cours(self, e) -> bool:
        jour = timezone.localdate()
        return (
            e.operation.statut == StatutOperation.VALIDEE
            and e.date_debut <= jour
            and (e.date_fin is None or jour <= e.date_fin)
        )

    def get_auteur(self, e) -> str | None:
        return nom_utilisateur(e.cree_par)


class NouvelleSerializer(serializers.Serializer):
    agent = CouvertureParams().fields["agent"]
    famille = serializers.BooleanField(default=False)
    conjoint = serializers.PrimaryKeyRelatedField(
        queryset=Conjoint.objects.all(), allow_null=True, default=None
    )
    enfant = serializers.PrimaryKeyRelatedField(
        queryset=Enfant.objects.all(), allow_null=True, default=None
    )
    # Their absence is answered by the rules, with the rest.
    date_debut = serializers.DateField(allow_null=True, default=None)
    date_fin = serializers.DateField(allow_null=True, default=None)
    motif = serializers.CharField(allow_blank=True, default="", max_length=255)

    def validate(self, attrs):
        conjoint, enfant = attrs.pop("conjoint"), attrs.pop("enfant")
        if conjoint and enfant:
            raise serializers.ValidationError({"beneficiaire": [UN_BENEFICIAIRE]})
        return {**attrs, "dependant": conjoint or enfant}


class FinSerializer(serializers.Serializer):
    date_fin = serializers.DateField(allow_null=True, default=None)


class ExclusionsPagination(PageNumberPagination):
    page_size = 25


class ExclusionViewSet(Services, mixins.ListModelMixin, viewsets.GenericViewSet):
    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = ExclusionsPagination
    serializer_class = ExclusionSerializer
    queryset = Exclusion.objects.select_related(
        "agent", "conjoint", "enfant", "operation", "cree_par__agent"
    ).prefetch_related("operation__decisions")

    def filter_queryset(self, queryset):
        if self.action != "list":
            return queryset
        for mot in self.request.query_params.get("q", "")[:100].split():
            queryset = queryset.filter(
                Q(agent__matricule__icontains=mot)
                | Q(agent__nom__unaccent__icontains=mot)
                | Q(agent__postnom__unaccent__icontains=mot)
                | Q(agent__prenom__unaccent__icontains=mot)
                | Q(conjoint__nom__unaccent__icontains=mot)
                | Q(conjoint__prenom__unaccent__icontains=mot)
                | Q(enfant__nom__unaccent__icontains=mot)
                | Q(enfant__prenom__unaccent__icontains=mot)
            )
        if self.request.query_params.get("en_cours") == "oui":
            jour = timezone.localdate()
            queryset = queryset.filter(
                Q(date_fin__isnull=True) | Q(date_fin__gte=jour),
                operation__statut=StatutOperation.VALIDEE, date_debut__lte=jour,
            )  # fmt: skip
        return queryset

    def json(self, exclusion) -> dict:
        return self.get_serializer(self.get_queryset().get(pk=exclusion.pk)).data

    def create(self, request):
        data = self.valider(NouvelleSerializer, request.data)
        exclusion = self.faire(
            exclusions.saisir, request_author(request), data["agent"], data["dependant"],
            data["famille"], data["date_debut"], data["date_fin"], data["motif"],
        )  # fmt: skip
        return Response(self.json(exclusion), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def fin(self, request, pk=None):
        fin = self.valider(FinSerializer, request.data)["date_fin"]
        exclusion = self.get_object()
        self.faire(exclusions.mettre_fin, exclusion, fin, request_author(request))
        return Response(self.json(exclusion))
