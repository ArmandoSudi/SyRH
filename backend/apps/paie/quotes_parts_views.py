"""« Éléments du mois »: the agents' share of the care (agent share D10 to D13). It says how much,
never for what: Rémunération does not read the care."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.social import quotes_parts
from apps.validations.serializers import nom_agent

from .models import PeriodePaie, RubriquePaie
from .periodes import blocage
from .saisie_views import SaisiePermission
from .views import MoisSerializer


class RepriseSerializer(MoisSerializer):
    rubrique = serializers.PrimaryKeyRelatedField(
        queryset=RubriquePaie.objects.all(),
        error_messages=dict.fromkeys(("required", "null"), "Choisissez une rubrique."),
    )
    taux = serializers.DecimalField(
        max_digits=10, decimal_places=2, allow_null=True, default=None,
        error_messages={"invalid": quotes_parts.TAUX_BORNES},
    )  # fmt: skip


class QuotesPartsView(APIView):
    """GET ?mois=YYYY-MM: the shares to take, by agent; POST takes them into the month."""

    permission_classes = [SaisiePermission]

    def periode(self, mois) -> PeriodePaie:
        periode = PeriodePaie.objects.prefetch_related("clotures__operation").filter(mois=mois)
        if not (trouvee := periode.first()):
            raise Http404
        return trouvee

    def get(self, request):
        filtre = MoisSerializer(data=request.query_params)
        filtre.is_valid(raise_exception=True)
        periode = self.periode(filtre.validated_data["mois"])
        dues = quotes_parts.dues()
        absents = quotes_parts.absents(periode.mois, [d.agent.pk for d in dues])
        return Response({
            "blocage": blocage(periode),
            "agents": [
                {
                    "agent": d.agent.pk, "matricule": d.agent.matricule, "nom": nom_agent(d.agent),
                    "usd": f"{d.montant('USD'):.2f}", "cdf": f"{d.montant('CDF'):.2f}",
                    "en_service": d.agent.pk not in absents,
                }
                for d in dues
            ],
            "rubriques": [
                {"id": r.pk, "code": r.code, "libelle": r.libelle}
                for r in quotes_parts.retenues(periode.mois)
            ],
        })  # fmt: skip

    def post(self, request):
        serializer = RepriseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            faite = quotes_parts.reprendre(
                self.periode(data["mois"]), data["rubrique"], data["taux"], request_author(request)
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return Response(
            {
                "saisies": len(faite.saisies),
                "absents": [nom_agent(a) for a in faite.absents],
                "deja": [nom_agent(a) for a in faite.deja],
            },
            status=status.HTTP_201_CREATED,
        )
