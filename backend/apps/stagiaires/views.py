"""The interns' register (interns D1 to D19): the shared API of apps.registres.views, and

GET   /api/stagiaires/etablissements/               the schools already used (D3)
GET   /api/stagiaires/primes/?mois=YYYY-MM          the month's allowances (D16)
GET   /api/stagiaires/primes/export/                the same as an .xlsx
POST  /api/stagiaires/<id>/stages/<id>/attestation/ its certificate, issued once (D14)

The allowances come with view_primes: for everyone else the key is absent.
"""

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from apps.agents.conge_views import PlanningSerializer
from apps.agents.import_views import XLSX
from apps.core.mixins import request_author
from apps.referentiels.models import TypeStage
from apps.registres.views import FiltreSerializer, RegistreViewSet, mots
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import services
from .models import Stage
from .primes import classeur, primes

PRIMES = "stagiaires.view_primes"


class FiltreStageSerializer(FiltreSerializer):
    etablissement = serializers.CharField(required=False, allow_blank=True, max_length=150)
    type = serializers.PrimaryKeyRelatedField(queryset=TypeStage.objects.all(), required=False)


class StagiaireViewSet(RegistreViewSet):
    registre = services.registre
    CHAMPS = ("type", "etablissement", "filiere", "unite", "encadreur", "date_debut", "date_fin",
              "prime")  # fmt: skip
    liees = ("stagiaire", "type", "unite", "encadreur", "operation", "annule_par__agent",
             "attestation_par__agent")  # fmt: skip
    filtre = FiltreStageSerializer
    LECTURE = {"primes": PRIMES, "primes_export": PRIMES}
    REFUS = "Vous ne pouvez pas modifier le registre des stagiaires."
    REFUS_LECTURE = "Vous ne pouvez pas consulter le registre des stagiaires."

    def champs_json(self, periode: Stage, user) -> dict:
        data = {
            "type": periode.type_id,
            "type_nom": periode.type.nom,
            "etablissement": periode.etablissement,
            "filiere": periode.filiere,
            "encadreur": {
                "id": periode.encadreur_id,
                "matricule": periode.encadreur.matricule,
                "nom": nom_agent(periode.encadreur),
            },
            "numero_attestation": periode.numero_attestation,
            "date_attestation": periode.date_attestation,
            "attestation_par_nom": nom_utilisateur(periode.attestation_par),
        }
        if user.has_perm(PRIMES):
            data["prime"] = None if periode.prime is None else str(periode.prime)
        return data

    def filtrer(self, rows, filtres: dict):
        rows = mots(rows, ("etablissement",), filtres.get("etablissement"))
        return rows.filter(type=filtres["type"]) if filtres.get("type") else rows

    def attestation(self, request, pk=None, periode_pk=None):
        return self.faire(services.attester, self.periode(), request_author(request))

    def primes_du_mois(self, request) -> dict:
        params = PlanningSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        return primes(params.validated_data.get("mois") or timezone.localdate().replace(day=1))

    def primes(self, request):
        return Response(self.primes_du_mois(request))

    def primes_export(self, request):
        data = self.primes_du_mois(request)
        response = HttpResponse(classeur(data), content_type=XLSX)
        nom = f"primes-de-stage-{data['mois']}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{nom}"'
        return response

    def etablissements(self, request):
        noms = Stage.objects.order_by("etablissement").values_list("etablissement", flat=True)
        return Response(list(noms.distinct()))
