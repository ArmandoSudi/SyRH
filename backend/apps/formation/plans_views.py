"""The needs, the yearly plan and its budget (training plan).

GET   /api/formation/plans/?annee=2026        the plan in force, the one in preparation, the budget
POST  /api/formation/plans/                   {annee}: a new version, from the last one and needs
POST  /api/formation/plans/<id>/lignes/       {lignes: [{formation, agents, cout, trimestre}]}
POST  /api/formation/plans/<id>/besoins/      adds the needs it does not cover
POST  /api/formation/plans/<id>/soumettre/
GET   /api/formation/besoins/?annee=2026
POST  /api/formation/besoins/
PATCH /api/formation/besoins/<id>/
POST  /api/formation/besoins/<id>/ecarter/    {motif}
POST  /api/formation/besoins/<id>/reprendre/
"""

from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.mixins import request_author
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission, ModelRulesSerializerMixin
from apps.social.tarifs_views import Services

from . import plans
from .models import AGENTS_MIN, ANNEE_BORNES, Besoin, Formation, LignePlan, PlanFormation
from .sessions_views import MotifSerializer
from .views import EcritureFormation, obligatoires


class AnneeSerializer(serializers.Serializer):
    annee = serializers.IntegerField(
        required=False, min_value=2000, max_value=2100,
        error_messages={"min_value": ANNEE_BORNES, "max_value": ANNEE_BORNES},
    )  # fmt: skip

    def validate(self, attrs):
        return {"annee": timezone.localdate().year} | attrs


class LignePlanSerializer(serializers.ModelSerializer):
    intitule = serializers.CharField(source="formation.intitule", read_only=True)
    formation = serializers.PrimaryKeyRelatedField(
        queryset=Formation.objects.all(),
        error_messages=dict.fromkeys(("required", "null"), "Choisissez la formation."),
    )

    class Meta:
        model = LignePlan
        fields = ["formation", "intitule", "agents", "cout", "trimestre"]
        validators = []
        extra_kwargs = {
            "agents": {
                "min_value": 1,
                "error_messages": dict.fromkeys(("required", "null", "min_value"), AGENTS_MIN),
            }
        }


class LignesSerializer(serializers.Serializer):
    lignes = LignePlanSerializer(many=True)


class PlanSerializer(serializers.ModelSerializer):
    statut = serializers.CharField(source="operation.statut")
    statut_libelle = serializers.CharField(source="operation.get_statut_display")
    rejet = serializers.SerializerMethodField()
    budget = serializers.DecimalField(max_digits=14, decimal_places=2)
    lignes = LignePlanSerializer(many=True)

    class Meta:
        model = PlanFormation
        fields = ["id", "annee", "numero", "statut", "statut_libelle", "rejet", "modifiable",
                  "budget", "lignes"]  # fmt: skip

    def get_rejet(self, plan) -> str | None:
        if plan.operation.statut != "rejetee":
            return None
        return plan.operation.decisions.order_by("-pk").values_list("motif", flat=True).first()


class PlanViewSet(Services, viewsets.GenericViewSet):
    MODULE = "formation"
    permission_classes = [ModelPermission]
    queryset = PlanFormation.objects.select_related("operation")

    def rendre(self, annee: int, code=status.HTTP_200_OK) -> Response:
        def plan(lu):
            return PlanSerializer(lu).data if lu else None

        return Response({
            "annee": annee,
            "en_vigueur": plan(plans.en_vigueur(annee)),
            "en_preparation": plan(plans.en_preparation(annee)),
            **plans.suivi(annee),
        }, code)  # fmt: skip

    def list(self, request):
        return self.rendre(self.valider(AnneeSerializer, request.query_params)["annee"])

    def create(self, request):
        annee = self.valider(AnneeSerializer, request.data)["annee"]
        self.faire(plans.creer, annee, request_author(request))
        return self.rendre(annee, status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def lignes(self, request, pk=None):
        lignes = self.valider(LignesSerializer, request.data)["lignes"]
        plan = self.get_object()
        self.faire(plans.enregistrer, plan, lignes, request_author(request))
        return self.rendre(plan.annee)

    @action(detail=True, methods=["post"])
    def besoins(self, request, pk=None):
        plan = self.get_object()
        self.faire(plans.ajouter_besoins, plan, request_author(request))
        return self.rendre(plan.annee)

    @action(detail=True, methods=["post"])
    def soumettre(self, request, pk=None):
        plan = self.get_object()
        self.faire(plans.soumettre, plan, request_author(request))
        return self.rendre(plan.annee)


class BesoinSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    formation_intitule = serializers.CharField(source="formation.intitule", read_only=True)
    unite_nom = serializers.CharField(source="unite.nom", read_only=True)
    priorite_libelle = serializers.CharField(source="get_priorite_display", read_only=True)
    etat = serializers.SerializerMethodField()

    class Meta:
        model = Besoin
        fields = ["id", "annee", "unite", "unite_nom", "formation", "formation_intitule", "agents",
                  "priorite", "priorite_libelle", "motif", "motif_ecart", "etat"]  # fmt: skip
        read_only_fields = ["motif_ecart"]
        extra_kwargs = obligatoires(
            unite="Choisissez le service.", formation="Choisissez la formation.",
            agents="Indiquez le nombre d'agents.", annee="Indiquez l'année.",
        )  # fmt: skip

    def get_etat(self, besoin) -> str:
        """What the plan makes of it (D2)."""
        if besoin.motif_ecart:
            return "ecarte"
        if besoin.formation_id in self.au_plan(besoin.annee, "en_vigueur"):
            return "au_plan"
        if besoin.formation_id in self.au_plan(besoin.annee, "en_preparation"):
            return "en_preparation"
        return "a_etudier"

    def au_plan(self, annee: int, quel: str) -> set[int]:
        vus = self.context.setdefault("plans", {})
        if (annee, quel) not in vus:
            plan = getattr(plans, quel)(annee)
            vus[annee, quel] = {li.formation_id for li in plan.lignes.all()} if plan else set()
        return vus[annee, quel]


class BesoinViewSet(Services, EcritureFormation, mixins.ListModelMixin):
    queryset = Besoin.objects.select_related("formation", "unite")
    serializer_class = BesoinSerializer

    def get_queryset(self):
        if self.action != "list":
            return super().get_queryset()
        annee = self.valider(AnneeSerializer, self.request.query_params)["annee"]
        return super().get_queryset().filter(annee=annee)

    @action(detail=True, methods=["post"])
    def ecarter(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        besoin = self.faire(plans.ecarter, self.get_object(), motif, request_author(request))
        return Response(self.get_serializer(besoin).data)

    @action(detail=True, methods=["post"])
    def reprendre(self, request, pk=None):
        besoin = self.faire(plans.reprendre, self.get_object(), request_author(request))
        return Response(self.get_serializer(besoin).data)
