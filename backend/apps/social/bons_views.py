"""The care vouchers (care vouchers D19, D23, D24).

GET   /api/social/bons/              by page, newest first: q, debut, fin, prestataire, type_soin,
                                     urgence (oui, non)
POST  /api/social/bons/              issues one: agent, conjoint or enfant, prestataire, type_soin
POST  /api/social/bons/urgence/      an emergency's, submitted at once: date_soins and motif too
GET   /api/social/bons/<id>/
PATCH /api/social/bons/<id>/         a rejected emergency, corrected and submitted again
GET   /api/social/bons/couverture/   ?agent=&jour=: who may receive one, and why not the others
GET   /api/social/bons/validite/     the last day of the voucher about to be issued
GET, POST /api/social/types-soin/, PATCH /api/social/types-soin/<id>/

Whoever opens Social reads; writing needs the model's own permission.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.agents.models import Agent, Conjoint, Enfant
from apps.agents.recherche import sans_accents
from apps.core.mixins import request_author
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission, ModelRulesSerializerMixin, as_drf_errors
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_utilisateur

from . import bons
from .models import TYPE_SOIN_NOM, UN_BENEFICIAIRE, BonDeSoins, Prestataire, TypeSoin
from .views import EcritureSociale


class TypeSoinSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    class Meta:
        model = TypeSoin
        fields = ["id", "nom", "propose"]
        validators = []  # the model's own rules answer, on their field
        extra_kwargs = {
            "nom": {"error_messages": dict.fromkeys(("required", "null", "blank"), TYPE_SOIN_NOM)}
        }


class TypeSoinViewSet(EcritureSociale, mixins.ListModelMixin):
    serializer_class = TypeSoinSerializer
    queryset = TypeSoin.objects.all()


class BonSerializer(serializers.ModelSerializer):
    """A voucher as it was issued (D4)."""

    lien = serializers.CharField(source="lien.value")
    lien_libelle = serializers.CharField(source="lien.label")
    emetteur = serializers.SerializerMethodField()
    validation = serializers.SerializerMethodField()

    class Meta:
        model = BonDeSoins
        fields = ["id", "numero", "agent", "agent_matricule", "agent_nom", "beneficiaire_nom",
                  "beneficiaire_naissance", "lien", "lien_libelle", "prestataire",
                  "prestataire_nom", "type_soin", "type_soin_nom", "date_emission", "date_fin",
                  "urgence", "date_soins", "motif", "conjoint", "enfant", "validation",
                  "emetteur", "date_creation"]  # fmt: skip
        read_only_fields = fields

    def get_emetteur(self, bon) -> str | None:
        return nom_utilisateur(bon.cree_par)

    def get_validation(self, bon) -> dict | None:
        """Where an emergency stands in the circuit, or None (D26)."""
        operation = bon.operation
        if operation is None:
            return None
        rejetee = operation.statut == StatutOperation.REJETEE
        rejets = [d.motif for d in operation.decisions.all() if d.resultat == "rejetee"]
        return {
            "statut": operation.statut,
            "statut_libelle": operation.get_statut_display(),
            "dernier_motif": rejets[-1] if rejetee and rejets else None,
            "peut_corriger": rejetee and operation.auteur_id == self.context["request"].user.pk,
        }


class CouvertureParams(serializers.Serializer):
    agent = serializers.PrimaryKeyRelatedField(
        queryset=Agent.objects.all(),
        error_messages={"required": "Choisissez l'agent.", "null": "Choisissez l'agent."},
    )
    jour = serializers.DateField(required=False)


class BeneficiaireParams(serializers.Serializer):
    """The agent, or one of their dependants, and the provider."""

    agent = CouvertureParams().fields["agent"]
    conjoint = serializers.PrimaryKeyRelatedField(
        queryset=Conjoint.objects.all(), required=False, allow_null=True, default=None
    )
    enfant = serializers.PrimaryKeyRelatedField(
        queryset=Enfant.objects.all(), required=False, allow_null=True, default=None
    )
    prestataire = serializers.PrimaryKeyRelatedField(
        queryset=Prestataire.objects.prefetch_related("conventions"),
        error_messages=dict.fromkeys(("required", "null"), "Choisissez le prestataire."),
    )

    def validate(self, attrs):
        conjoint, enfant = attrs.pop("conjoint"), attrs.pop("enfant")
        if conjoint and enfant:
            raise serializers.ValidationError({"beneficiaire": [UN_BENEFICIAIRE]})
        return {**attrs, "dependant": conjoint or enfant}


class NouveauBonSerializer(BeneficiaireParams):
    type_soin = serializers.PrimaryKeyRelatedField(
        queryset=TypeSoin.objects.all(),
        error_messages=dict.fromkeys(("required", "null"), "Choisissez le type de soin."),
    )


class UrgenceSerializer(NouveauBonSerializer):
    # Their absence is answered by the rules, with the rest.
    date_soins = serializers.DateField(allow_null=True, default=None)
    motif = serializers.CharField(allow_blank=True, default="", max_length=255)


class FiltresSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    debut = serializers.DateField(required=False)
    fin = serializers.DateField(required=False)
    prestataire = serializers.IntegerField(required=False)
    type_soin = serializers.IntegerField(required=False)
    urgence = serializers.ChoiceField(choices=["oui", "non"], required=False)


def filtrer(queryset, filtres: dict):
    """D23: the text on the number, the names kept and the matricule, word by word."""
    for mot in sans_accents(filtres.get("q") or "").split():
        queryset = queryset.filter(
            Q(numero__icontains=mot)
            | Q(agent_matricule__icontains=mot)
            | Q(agent_nom__unaccent__icontains=mot)
            | Q(beneficiaire_nom__unaccent__icontains=mot)
        )
    if "urgence" in filtres:
        queryset = queryset.filter(urgence=filtres["urgence"] == "oui")
    champs = {"debut": "date_emission__gte", "fin": "date_emission__lte",
              "prestataire": "prestataire", "type_soin": "type_soin"}  # fmt: skip
    return queryset.filter(**{c: filtres[f] for f, c in champs.items() if f in filtres})


class BonsPagination(PageNumberPagination):
    page_size = 25


class BonViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = BonsPagination
    serializer_class = BonSerializer
    queryset = BonDeSoins.objects.select_related("cree_par__agent", "operation").prefetch_related(
        "operation__decisions"
    )

    def filter_queryset(self, queryset):
        if self.action != "list":
            return queryset
        return filtrer(queryset, self.valider(FiltresSerializer, self.request.query_params))

    def valider(self, classe, data) -> dict:
        serializer = classe(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def faire(self, fonction, *args, **kwargs):
        try:
            return fonction(*args, **kwargs)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def json(self, bon) -> dict:
        return self.get_serializer(self.get_queryset().get(pk=bon.pk)).data

    def create(self, request):
        data = self.valider(NouveauBonSerializer, request.data)
        bon = self.faire(bons.emettre, **data, auteur=request_author(request))
        return Response(self.json(bon), status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def urgence(self, request):
        data = self.valider(UrgenceSerializer, request.data)
        bon = self.faire(bons.saisir_urgence, request_author(request), **data)
        return Response(self.json(bon), status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        bon = self.get_object()
        data = self.valider(UrgenceSerializer, request.data)
        return Response(
            self.json(self.faire(bons.corriger_urgence, bon, request_author(request), **data))
        )

    @action(detail=False, methods=["get"])
    def couverture(self, request):
        data = self.valider(CouvertureParams, request.query_params)
        agent = bons.charger(data["agent"].pk)
        lue = bons.couverture(agent, data.get("jour") or timezone.localdate())
        return Response(
            {
                "refus": lue.refus,
                "personnes": [
                    {"lien": p.lien.value, "lien_libelle": p.lien.label, "id": p.id, "nom": p.nom,
                     "naissance": p.naissance, "refus": p.refus}
                    for p in lue.personnes
                ],
            }
        )  # fmt: skip

    @action(detail=False, methods=["get"])
    def validite(self, request):
        data = self.valider(BeneficiaireParams, request.query_params)
        jour, agent = timezone.localdate(), bons.charger(data["agent"].pk)
        dependant = self.faire(bons.dependant_de, agent, data["dependant"])
        if erreurs := bons.refus(agent, dependant, data["prestataire"], jour):
            raise serializers.ValidationError(erreurs)
        validite = self.faire(bons.fin_de_validite, agent, dependant, data["prestataire"], jour)
        return Response({"fin": validite.fin, "raison": validite.raison})
