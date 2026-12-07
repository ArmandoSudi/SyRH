"""Sick leave and maternity previews (maternity and sickness D4, D7 to D10).

GET  /api/agents/<agent>/maladies/    the cumul of sick leave over the 12 months ending today
GET  /api/agents/<agent>/maladies/apercu/?type=&debut=&fin=[&absence=]
                                      a sick leave's days, the cumul with it and the limit
GET  /api/agents/<agent>/maternite/apercu/?type=&debut=
                                      the last day SyRH sets for a maternity leave (D4)
GET  /api/agents/absences/paie/?mois=YYYY-MM[&unite=]
                                      the month's validated sick and maternity leave, with
                                      their days and effect on pay (D11 to D13)

The previews are read by whoever reads agent files, like the absences themselves; the month
for pay needs view_absences_paie.
"""

import calendar
from datetime import date

from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.referentiels.models import NatureAbsence, TypeAbsence

from . import maladies
from .absence_views import AbsencePermission
from .conge_views import ApercuSerializer, PlanningSerializer
from .models import VALIDEE, Absence, Affectation, Agent
from .recherche import sous_unites

REFUS_PAIE = "Vous ne pouvez pas consulter les absences pour la paie."
NATURES_PAIE = (NatureAbsence.MALADIE, NatureAbsence.MATERNITE)  # phase 5.5 adds the others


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


def absences_paie(debut: date, unite=None) -> dict:
    """D11, D12: the validated sick and maternity leave with a day in the month starting on
    `debut`, each with its days in that month, to its actual end. The service is the agent's
    unit at the month's end, units below it included."""
    fin = debut.replace(day=calendar.monthrange(debut.year, debut.month)[1])
    affectation = (
        Affectation.objects.filter(VALIDEE)
        .filter(agent=OuterRef("agent_id"), date_effet__lte=fin)
        .order_by("-date_effet")
    )
    rows = (
        Absence.objects.filter(VALIDEE, type__nature__in=NATURES_PAIE, date_debut__lte=fin)
        .filter(date_annulation__isnull=True)
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .annotate(
            unite_au=Subquery(affectation.values("unite_id")[:1]),
            unite_nom=Subquery(affectation.values("unite__nom")[:1]),
        )
        .select_related("agent", "type")
        .order_by("agent__nom", "agent__postnom", "agent__prenom", "agent_id", "date_debut")
    )
    if unite:
        rows = rows.filter(unite_au__in=sous_unites(unite.pk))
    lignes = []
    for row in rows:
        du, au = max(row.date_debut, debut), min(row.fin_absence, fin)
        agent = row.agent
        lignes.append({
            "id": row.pk,
            "agent": agent.pk,
            "matricule": agent.matricule,
            "agent_nom": " ".join(p for p in (agent.nom, agent.postnom, agent.prenom) if p),
            "unite_nom": row.unite_nom,
            "type_nom": row.type.nom,
            "nature": row.type.nature,
            "effet_paie": row.type.effet_paie,
            "effet_paie_libelle": row.type.get_effet_paie_display(),
            "date_debut": row.date_debut,
            "fin_effective": row.fin_absence,
            "du": du,
            "au": au,
            "jours": (au - du).days + 1,
        })  # fmt: skip
    return {"mois": debut.strftime("%Y-%m"), "debut": debut, "fin": fin, "absences": lignes}


class AbsencesPaiePermission(AbsencePermission):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        self.message = REFUS_PAIE
        return request.user.has_perm("agents.view_absences_paie")


class AbsencesPaieView(APIView):
    """D11: the « Maladie et maternité » page."""

    permission_classes = [AbsencesPaiePermission]

    def get(self, request):
        data = PlanningSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        debut = data.validated_data.get("mois") or timezone.localdate().replace(day=1)
        return Response(absences_paie(debut, data.validated_data.get("unite")))
