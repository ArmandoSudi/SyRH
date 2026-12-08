"""Sick leave and maternity previews (maternity and sickness D4, D7 to D10).

GET  /api/agents/<agent>/maladies/    the cumul of sick leave over the 12 months ending today
GET  /api/agents/<agent>/maladies/apercu/?type=&debut=&fin=[&absence=]
                                      a sick leave's days, the cumul with it and the limit
GET  /api/agents/<agent>/maternite/apercu/?type=&debut=
                                      the last day SyRH sets for a maternity leave (D4)

The previews are read by whoever reads agent files, like the absences themselves. The month
for pay (D11 to D13) is in releve_views.
"""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.referentiels.models import NatureAbsence, TypeAbsence

from . import maladies
from .absence_views import AbsencePermission
from .conge_views import ApercuSerializer
from .models import Agent


class MaladiesView(APIView):
    """D19: the cumul today, for the fiche."""

    permission_classes = [AbsencePermission]

    def get(self, request, agent_pk=None):
        agent = get_object_or_404(Agent, pk=agent_pk)
        jour = timezone.localdate()
        return Response({
            "cumul": maladies.cumul(maladies.maladies_de(agent.pk), jour),
            "depuis": maladies.debut_periode(jour),
        })  # fmt: skip


class ApercuMaladieSerializer(ApercuSerializer):
    type = serializers.PrimaryKeyRelatedField(
        queryset=TypeAbsence.objects.filter(nature=NatureAbsence.MALADIE)
    )


class ApercuMaladieView(APIView):
    """D10: what the absence dialog shows under the dates of a sick leave."""

    permission_classes = [AbsencePermission]

    def get(self, request, agent_pk=None):
        agent = get_object_or_404(Agent, pk=agent_pk)
        data = ApercuMaladieSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        resultat = maladies.apercu(agent.pk, v["type"], v["debut"], v["fin"], v.get("absence"))
        return Response(resultat.as_dict())


class ApercuMaterniteSerializer(serializers.Serializer):
    debut = serializers.DateField()
    type = serializers.PrimaryKeyRelatedField(
        queryset=TypeAbsence.objects.filter(nature=NatureAbsence.MATERNITE)
    )


class ApercuMaterniteView(APIView):
    """D18: the last day the absence dialog shows."""

    permission_classes = [AbsencePermission]

    def get(self, request, agent_pk=None):
        agent = get_object_or_404(Agent, pk=agent_pk)
        data = ApercuMaterniteSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        return Response({"fin": maladies.fin_maternite(agent.pk, v["type"], v["debut"])})
