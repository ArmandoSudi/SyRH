"""What the care cost (medical consumption D8).

GET /api/social/consommation/?groupe=agent|beneficiaire|prestataire|mois&du=AAAA-MM&au=AAAA-MM
    &prestataire=<id>&agent=<id>&page=
GET /api/social/consommation/excel/  the same reading, whole, with its acts

Only who opens Social: it says who was cared for.
"""

from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination

from apps.referentiels.edition import ModelPermission

from . import consommation
from .factures_views import MoisField
from .models import FactureSoins
from .tarifs_views import Services, classeur

PERIODE = "La fin de la période précède son début."


class DemandeSerializer(serializers.Serializer):
    groupe = serializers.ChoiceField(choices=consommation.Groupe.choices)
    du = MoisField()
    au = MoisField()
    prestataire = serializers.IntegerField(required=False)
    agent = serializers.IntegerField(required=False)

    def validate(self, attrs):
        if attrs["au"] < attrs["du"]:
            raise serializers.ValidationError({"au": [PERIODE]})
        return attrs


class RangsPagination(PageNumberPagination):
    page_size = 50


def montants(valeurs: dict) -> dict[str, str]:
    return {devise: f"{valeur:.2f}" for devise, valeur in valeurs.items()}


class ConsommationViewSet(Services, viewsets.GenericViewSet):
    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = RangsPagination
    queryset = FactureSoins.objects.none()

    def lire(self, request) -> consommation.Consommation:
        data = self.valider(DemandeSerializer, request.query_params)
        data["groupe"] = consommation.Groupe(data["groupe"])
        return consommation.consommation(consommation.Demande(**data))

    def list(self, request):
        lue = self.lire(request)
        reponse = self.get_paginated_response([
            {"cle": r.cle, "nom": r.nom, "detail": r.detail, "agent": r.agent,
             "bons": len(r.bons), "actes": r.actes, "montants": montants(r.montants)}
            for r in self.paginate_queryset(lue.rangs)
        ])  # fmt: skip
        reponse.data |= {
            "totaux": montants(lue.totaux),
            "reductions": montants(lue.reductions),
        }
        return reponse

    @action(detail=False, methods=["get"])
    def excel(self, request):
        lue = self.lire(request)
        demande = lue.demande
        nom = f"consommation-{demande.groupe}-{demande.du:%Y-%m}-{demande.au:%Y-%m}.xlsx"
        return classeur(nom, consommation.classeur(lue))
