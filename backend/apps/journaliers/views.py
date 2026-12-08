"""The day labourers' register (day labourers D1 to D18): the shared API of apps.registres.views,
and

GET   /api/journaliers/taches/          the tasks already used (D2)
GET   /api/journaliers/jours/?mois=YYYY-MM  « Jours prestés »: the grid and the statement (D9, D11)
POST  /api/journaliers/jours/           {mois, changements: [{journalier, jour, preste}]}: tick and
                                        untick days, all or none
POST  /api/journaliers/jours/soumettre/ {mois}: submit the statement
GET   /api/journaliers/jours/export/    the statement as an .xlsx (D14)

The rates and days worked come with view_montants: for everyone else the keys are absent.
"""

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.agents.absence_views import drf
from apps.agents.conge_views import PlanningSerializer
from apps.agents.import_views import XLSX
from apps.agents.jours_paie import fin_du_mois
from apps.agents.releve_views import MoisSerializer, releve_json
from apps.core.mixins import request_author
from apps.referentiels.models import JourFerie
from apps.registres.views import FiltreSerializer, RegistreViewSet, mots

from . import jours, services
from .models import Engagement, Journalier

MONTANTS = "journaliers.view_montants"
SAISIR = "journaliers.change_jourpreste"
SOUMETTRE = "journaliers.soumettre_releve"
HORS_MOIS = "Les jours doivent être dans le mois."


class FiltreEngagementSerializer(FiltreSerializer):
    tache = serializers.CharField(required=False, allow_blank=True, max_length=150)


class JourSerializer(serializers.Serializer):
    journalier = serializers.PrimaryKeyRelatedField(queryset=Journalier.objects.all())
    jour = serializers.DateField()
    preste = serializers.BooleanField()


class JoursSerializer(MoisSerializer):
    changements = JourSerializer(many=True, allow_empty=False, max_length=5000)

    def validate(self, attrs):
        mois = attrs["mois"]
        if any(c["jour"].replace(day=1) != mois for c in attrs["changements"]):
            raise serializers.ValidationError({"changements": [HORS_MOIS]})
        return attrs


def ligne_json(ligne) -> dict:
    return {
        "engagement": ligne.engagement_id,
        "mois": ligne.mois.strftime("%Y-%m"),
        "nom": ligne.nom,
        "service": ligne.service,
        "tache": ligne.tache,
        "jours": ligne.jours,
        "taux": str(ligne.taux),
        "montant": str(ligne.montant),
    }


class JournalierViewSet(RegistreViewSet):
    registre = services.registre
    CHAMPS = ("unite", "tache", "date_debut", "date_fin", "taux")
    liees = ("journalier", "unite", "operation", "annule_par__agent")
    filtre = FiltreEngagementSerializer
    LECTURE = {"jours": MONTANTS, "export": MONTANTS}
    ECRITURE = {"enregistrer": SAISIR, "soumettre": SOUMETTRE}
    REFUS = "Vous ne pouvez pas modifier le registre des journaliers."
    REFUS_LECTURE = "Vous ne pouvez pas consulter le registre des journaliers."

    def champs_json(self, periode: Engagement, user) -> dict:
        data = {"tache": periode.tache}
        if user.has_perm(MONTANTS):
            data |= {"taux": str(periode.taux), "jours_prestes": periode.jours_prestes}
        return data

    def filtrer(self, rows, filtres: dict):
        return mots(rows, ("tache",), filtres.get("tache"))

    def taches(self, request):
        taches = Engagement.objects.order_by("tache").values_list("tache", flat=True)
        return Response(list(taches.distinct()))

    def mois_json(self, mois) -> dict:
        fin = fin_du_mois(mois)
        user = self.request.user
        etat = jours.releve_du_mois(mois)
        lignes = etat["lignes"]
        return {
            "mois": mois.strftime("%Y-%m"),
            "jours_feries": [
                {"date": jour, "nom": nom}
                for jour, nom in sorted(JourFerie.objects.noms(mois, fin).items())
            ],
            "peut_saisir": user.has_perm(SAISIR),
            "journaliers": jours.grille(mois),
            "releve": releve_json(etat["releve"]),
            "fige": etat["fige"],
            "blocage": etat["blocage"],
            "peut_soumettre": not etat["blocage"] and user.has_perm(SOUMETTRE),
            "lignes": [ligne_json(li) for li in lignes if li.mois == mois],
            "corrections": [ligne_json(li) for li in lignes if li.mois != mois],
            "total_jours": sum(li.jours for li in lignes),
            "total": str(sum((li.montant for li in lignes), Decimal("0.00"))),
        }

    def mois_demande(self):
        params = PlanningSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return params.validated_data.get("mois") or timezone.localdate().replace(day=1)

    def jours(self, request):
        return Response(self.mois_json(self.mois_demande()))

    def enregistrer(self, request):
        form = JoursSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        changements: dict = defaultdict(dict)
        noms = {}
        for c in form.validated_data["changements"]:
            changements[c["journalier"].pk][c["jour"]] = c["preste"]
            noms[c["journalier"].pk] = str(c["journalier"])
        refus = jours.enregistrer(changements, request_author(request))
        if refus:
            corps = [{"journalier": pk, "nom": noms[pk], "erreurs": m} for pk, m in refus.items()]
            return Response({"journaliers": corps}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.mois_json(form.validated_data["mois"]))

    def soumettre(self, request):
        form = MoisSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        mois = form.validated_data["mois"]
        try:
            jours.soumettre(mois, request_author(request))
        except DjangoValidationError as error:
            raise drf(error) from error
        return Response(self.mois_json(mois), status=status.HTTP_201_CREATED)

    def export(self, request):
        mois = self.mois_demande()
        fichier = jours.classeur(mois, jours.releve_du_mois(mois)["lignes"])
        response = HttpResponse(fichier, content_type=XLSX)
        response["Content-Disposition"] = f'attachment; filename="journaliers-{mois:%Y-%m}.xlsx"'
        return response
