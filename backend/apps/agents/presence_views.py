"""The « Présences » page (attendance report D12 to D16).

GET /api/agents/presences/?mois=YYYY-MM[&unite=]   the month's expected, present and absent days
                                                   by agent and by service, with the rate
GET /api/agents/presences/export/                  the same figures as an .xlsx

For whoever opens « Présences » (access_personnel). No reason and no document here.
"""

from datetime import date

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission

from .conge_views import PlanningSerializer
from .import_views import XLSX
from .presences import classeur, presences

REFUS = "Vous ne pouvez pas consulter l'état de présence."
MOIS_FUTUR = "Ce mois n'a pas encore commencé."


class PresencesPermission(BasePermission):
    message = REFUS

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.has_perm(module_permission("personnel"))
        )


class PresencesSerializer(PlanningSerializer):
    def validate_mois(self, value: str) -> date:
        mois = super().validate_mois(value)
        if mois > timezone.localdate():
            raise serializers.ValidationError(MOIS_FUTUR)
        return mois


class PresencesView(APIView):
    permission_classes = [PresencesPermission]

    def donnees(self, request) -> dict:
        params = PresencesSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        mois = params.validated_data.get("mois") or timezone.localdate().replace(day=1)
        return presences(mois, params.validated_data.get("unite"))

    def get(self, request):
        return Response(self.donnees(request))


class PresencesExportView(PresencesView):
    """D14."""

    def get(self, request):
        data = self.donnees(request)
        response = HttpResponse(classeur(data), content_type=XLSX)
        nom = f"etat-de-presence-{data['mois']}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{nom}"'
        return response
