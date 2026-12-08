"""The day labourers' register (day labourers D1 to D18): the shared API of apps.registres.views,
and

GET   /api/journaliers/taches/      the tasks already used (D2)

The rates come with view_montants: for everyone else the key is absent.
"""

from rest_framework import serializers
from rest_framework.response import Response

from apps.registres.views import FiltreSerializer, RegistreViewSet, mots

from . import services
from .models import Engagement

MONTANTS = "journaliers.view_montants"


class FiltreEngagementSerializer(FiltreSerializer):
    tache = serializers.CharField(required=False, allow_blank=True, max_length=150)


class JournalierViewSet(RegistreViewSet):
    registre = services.registre
    CHAMPS = ("unite", "tache", "date_debut", "date_fin", "taux")
    liees = ("journalier", "unite", "operation", "annule_par__agent")
    filtre = FiltreEngagementSerializer
    REFUS = "Vous ne pouvez pas modifier le registre des journaliers."
    REFUS_LECTURE = "Vous ne pouvez pas consulter le registre des journaliers."

    def champs_json(self, periode: Engagement, user) -> dict:
        data = {"tache": periode.tache}
        if user.has_perm(MONTANTS):
            data["taux"] = str(periode.taux)
        return data

    def filtrer(self, rows, filtres: dict):
        return mots(rows, ("tache",), filtres.get("tache"))

    def taches(self, request):
        taches = Engagement.objects.order_by("tache").values_list("tache", flat=True)
        return Response(list(taches.distinct()))
