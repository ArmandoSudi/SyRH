"""The care vouchers (care vouchers D19, D23, D24).

GET   /api/social/bons/              by page, newest first: q, debut, fin, prestataire, type_soin,
                                     urgence (oui, non)
POST  /api/social/bons/              issues one: agent, conjoint or enfant, prestataire, type_soin
POST  /api/social/bons/urgence/      an emergency's, submitted at once: date_soins and motif too
GET   /api/social/bons/<id>/
PATCH /api/social/bons/<id>/         a rejected emergency, corrected and submitted again
GET   /api/social/bons/couverture/   ?agent=&jour=: who may receive one, and why not the others
GET   /api/social/bons/validite/     the last day of the voucher about to be issued
POST  /api/social/bons/<id>/imprimer/  records a print and answers its PDF
POST  /api/social/bons/verifier/  code: the voucher of a code read on a paper
GET   /api/social/bons/a-revoir/  the open vouchers whose right has ended, with the reason
POST, DELETE /api/social/bons/<id>/utilisation/  date_soins: marks it used, or withdraws the mark
POST  /api/social/bons/<id>/annulation/  motif: cancels it for good
GET, POST /api/social/types-soin/, PATCH /api/social/types-soin/<id>/

Whoever opens Social reads, and checks a code; writing needs the model's own permission.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.agents.models import Agent, Conjoint, Enfant
from apps.agents.recherche import sans_accents
from apps.core.mixins import request_author
from apps.core.pdf import reponse_pdf
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission, ModelRulesSerializerMixin, as_drf_errors
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_utilisateur

from . import bons
from .models import (
    MOTIF_ANNULATION,
    TYPE_SOIN_NOM,
    UN_BENEFICIAIRE,
    BonDeSoins,
    Prestataire,
    StatutBon,
    TypeSoin,
)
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
    # "" for an emergency that does not count (voucher lifecycle D2).
    statut = serializers.CharField()
    statut_libelle = serializers.SerializerMethodField()
    validation = serializers.SerializerMethodField()

    class Meta:
        model = BonDeSoins
        fields = ["id", "numero", "agent", "agent_matricule", "agent_nom", "beneficiaire_nom",
                  "beneficiaire_naissance", "lien", "lien_libelle", "prestataire",
                  "prestataire_nom", "type_soin", "type_soin_nom", "date_emission", "date_fin",
                  "urgence", "date_soins", "motif", "conjoint", "enfant", "validation",
                  "statut", "statut_libelle", "emetteur", "date_creation"]  # fmt: skip
        read_only_fields = fields

    def get_emetteur(self, bon) -> str | None:
        return nom_utilisateur(bon.cree_par)

    def get_statut_libelle(self, bon) -> str:
        return StatutBon(bon.statut).label if bon.statut else ""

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


class BonDetailSerializer(BonSerializer):
    """One voucher, with its prints (voucher printing D13, D15) and what became of it (voucher
    lifecycle D9, D14)."""

    impressions = serializers.SerializerMethodField()
    expire = serializers.SerializerMethodField()
    utilisation = serializers.SerializerMethodField()
    annulation = serializers.SerializerMethodField()
    # Why the right has ended since the issue, or "".
    a_revoir = serializers.SerializerMethodField()
    peut_annuler = serializers.SerializerMethodField()

    class Meta(BonSerializer.Meta):
        fields = [*BonSerializer.Meta.fields, "impressions", "expire", "utilisation",
                  "annulation", "a_revoir", "peut_annuler"]  # fmt: skip
        read_only_fields = fields

    def get_impressions(self, bon) -> list[dict]:
        return [
            {"rang": i.rang, "le": i.date_creation, "par": nom_utilisateur(i.cree_par)}
            for i in bon.impressions.select_related("cree_par__agent")
        ]

    def get_expire(self, bon) -> bool:
        """An emergency's care is already given: it has no last day to pass."""
        return not bon.urgence and bon.date_fin < timezone.localdate()

    def get_utilisation(self, bon) -> dict | None:
        """Only the mark in force; an emergency carries its own day."""
        lue = bon.utilisations.filter(retiree=False).select_related("cree_par__agent").first()
        if lue is None:
            return None
        return {"date_soins": lue.date_soins, "le": lue.date_creation,
                "par": nom_utilisateur(lue.cree_par)}  # fmt: skip

    def get_annulation(self, bon) -> dict | None:
        lue = getattr(bon, "annulation", None)
        if lue is None:
            return None
        return {"motif": lue.motif, "le": lue.date_creation, "par": nom_utilisateur(lue.cree_par)}

    def get_a_revoir(self, bon) -> str:
        if bon.statut != StatutBon.EMIS:
            return ""
        return bons.a_revoir(bon=bon).get(bon.pk, "")

    def get_peut_annuler(self, bon) -> bool:
        """What the rules of annuler() would accept from this reader."""
        user = self.context["request"].user
        if not user.has_perm("social.add_annulationbon"):
            return False
        if bon.urgence:
            return bon.statut == StatutBon.UTILISE and user.has_perm("social.annuler_urgence")
        return bon.statut in (StatutBon.EMIS, StatutBon.EXPIRE)


class UtilisationSerializer(serializers.Serializer):
    date_soins = serializers.DateField(
        error_messages=dict.fromkeys(("required", "null"), bons.JOUR_OBLIGATOIRE)
    )


class AnnulationSerializer(serializers.Serializer):
    motif = serializers.CharField(
        max_length=255,
        error_messages=dict.fromkeys(("required", "null", "blank"), MOTIF_ANNULATION),
    )


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(
        max_length=50,
        error_messages=dict.fromkeys(("required", "null", "blank", "max_length"), bons.CODE_FORME),
    )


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
    statut = serializers.ChoiceField(choices=[*StatutBon.values, "a_revoir"], required=False)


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
    if filtres.get("statut") == "a_revoir":
        queryset = queryset.filter(pk__in=bons.a_revoir())
    elif "statut" in filtres:
        queryset = queryset.filter(statut=filtres["statut"])
    champs = {"debut": "date_emission__gte", "fin": "date_emission__lte",
              "prestataire": "prestataire", "type_soin": "type_soin"}  # fmt: skip
    return queryset.filter(**{c: filtres[f] for f, c in champs.items() if f in filtres})


class BonsPagination(PageNumberPagination):
    page_size = 25


class BonPermission(ModelPermission):
    """Printing has its own right; a check writes nothing, so reading is enough (D19)."""

    message = "Vous ne pouvez ni émettre, ni imprimer, ni modifier l'état d'un bon de soins."
    PROPRES = {
        ("imprimer", "POST"): "social.add_impressionbon",
        ("utilisation", "POST"): "social.add_utilisationbon",
        ("retirer_utilisation", "DELETE"): "social.change_utilisationbon",
        ("annulation", "POST"): "social.add_annulationbon",
    }

    def has_permission(self, request, view):
        if view.action == "verifier":
            return request.user.has_perm(module_permission("social"))
        droit = self.PROPRES.get((view.action, request.method))
        if droit and not request.user.has_perm(droit):
            return False
        return super().has_permission(request, view)


class BonViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    MODULE = "social"
    permission_classes = [BonPermission]
    pagination_class = BonsPagination
    queryset = BonDeSoins.objects.select_related("cree_par__agent", "operation").prefetch_related(
        "operation__decisions"
    )

    def get_serializer_class(self):
        return BonSerializer if self.action == "list" else BonDetailSerializer

    def get_queryset(self):
        return super().get_queryset().avec_statut(timezone.localdate())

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

    @action(detail=True, methods=["post"])
    def imprimer(self, request, pk=None):
        impression, contenu = self.faire(bons.imprimer, self.get_object(), request_author(request))
        nom = impression.bon.numero.replace("/", "-")
        suffixe = f"-duplicata-{impression.rang - 1}" if impression.rang > 1 else ""
        return reponse_pdf(f"bon-{nom}{suffixe}.pdf", contenu)

    @action(detail=True, methods=["post"])
    def utilisation(self, request, pk=None):
        data = self.valider(UtilisationSerializer, request.data)
        bon = self.get_object()
        self.faire(bons.utiliser, bon, data["date_soins"], request_author(request))
        return Response(self.json(bon))

    @utilisation.mapping.delete
    def retirer_utilisation(self, request, pk=None):
        bon = self.get_object()
        self.faire(bons.retirer_utilisation, bon, request_author(request))
        return Response(self.json(bon))

    @action(detail=True, methods=["post"])
    def annulation(self, request, pk=None):
        data = self.valider(AnnulationSerializer, request.data)
        bon = self.get_object()
        self.faire(bons.annuler, bon, data["motif"], request_author(request))
        return Response(self.json(bon))

    @action(detail=False, methods=["get"], url_path="a-revoir")
    def a_revoir(self, request):
        return Response([{"id": pk, "raison": raison} for pk, raison in bons.a_revoir().items()])

    @action(detail=False, methods=["post"])
    def verifier(self, request):
        data = self.valider(CodeSerializer, request.data)
        return Response(self.json(self.faire(bons.verifier_code, data["code"])))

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
