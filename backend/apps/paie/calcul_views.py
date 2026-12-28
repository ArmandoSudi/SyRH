"""« Calcul »: a month's pay, for Rémunération, its chef and the Direction RH. Computed at each call
until the closing is submitted, then read from what it saved (payroll run D3, D4, D9, D21,
specs/2026-12-16-payroll-run). reponses.py builds both."""

from django.http import Http404
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.referentiels.models import ParametreManquant

from .calcul_mois import PaieDuMois
from .controle import MOIS_CLOTURE
from .models import CloturePaie, EtatPeriode, PeriodePaie
from .reponses import LIGNE, reponse_agent, reponse_ligne, reponse_mois
from .views import MoisSerializer


class CalculPermission(BasePermission):
    message = "Vous ne pouvez pas voir le calcul de la paie."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.has_perm(module_permission("paie"))
            and user.has_perm("paie.view_calcul")
        )


class CalculView(APIView):
    """GET ?mois=YYYY-MM: a row per agent, by name, with the totals of those computed."""

    permission_classes = [CalculPermission]

    def periode(self, request) -> PeriodePaie:
        filtre = MoisSerializer(data=request.query_params)
        filtre.is_valid(raise_exception=True)
        return self.du_mois(filtre.validated_data["mois"])

    def du_mois(self, mois) -> PeriodePaie:
        periode = (
            PeriodePaie.objects.prefetch_related("clotures__operation").filter(mois=mois).first()
        )
        if periode is None:
            raise Http404
        return periode

    def enregistree(self, periode: PeriodePaie) -> CloturePaie | None:
        """The closing whose figures are the month's, or None when they are computed."""
        cloture = periode.cloture
        if cloture is not None and cloture.fait_foi:
            return cloture
        if periode.etat == EtatPeriode.CLOTUREE:
            raise serializers.ValidationError({"mois": [MOIS_CLOTURE]})
        return None

    def calculer(self, periode: PeriodePaie, agents=None) -> PaieDuMois:
        try:
            return PaieDuMois.calculer(periode.mois, agents)
        except ParametreManquant as error:
            raise serializers.ValidationError({"mois": [str(error)]}) from error

    def get(self, request):
        periode = self.periode(request)
        cloture = self.enregistree(periode)
        if cloture is None:
            paie = self.calculer(periode)
            corps = reponse_mois(paie)
            agents = [reponse_ligne(p) for p in paie.lignes]
            enregistre = None
        else:
            corps = cloture.calcul
            details = cloture.bulletins.values_list("detail", flat=True)
            agents = [{champ: detail.get(champ) for champ in LIGNE} for detail in details]
            enregistre = {
                "le": cloture.date_creation,
                "statut": cloture.operation.statut,
                "statut_libelle": cloture.operation.get_statut_display(),
            }
        return Response({**corps, "etat": periode.etat, "enregistre": enregistre, "agents": agents})


class CalculAgentView(CalculView):
    """GET <agent>/?mois=: the same row, with its periods and its absences."""

    def get(self, request, pk):
        periode = self.periode(request)
        cloture = self.enregistree(periode)
        if cloture is not None:
            bulletin = cloture.bulletins.filter(agent_id=pk).first()
            if bulletin is None:
                raise Http404
            return Response(bulletin.detail)
        paie = self.calculer(periode, [pk])
        if not paie.lignes:
            raise Http404
        return Response(reponse_agent(paie.variables.source, paie.lignes[0]))
