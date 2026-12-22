"""« Double paie » (parallel run D13 to D22, specs/2026-12-22-parallel-run).

GET    /api/paie/double/                     the run, its months, what the switch waits for
POST   /api/paie/double/                     start it from ?mois; DELETE cancels it
GET    /api/paie/double/<mois>/              the comparison of a month
GET    /api/paie/double/<mois>/modele/       the Excel template of its official figures
POST   /api/paie/double/<mois>/import/       the filled template: the comparison, or the errors

Read by Rémunération, its chef and the Direction RH; written by the first two."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.serializers import nom_utilisateur

from . import double_comparaison, double_fichier, double_paie
from .calcul_views import CalculPermission, CalculView
from .controle_views import XLSX
from .models import DoublePaie, PaieOfficielle, PeriodePaie
from .views import MoisSerializer

FICHIER_MANQUANT = "Choisissez le fichier à importer."


class DoublePermission(CalculPermission):
    """These are salaries: with the calculation's right, and the run's own (D22)."""

    message = "Vous n'avez pas accès à la double paie."

    def has_permission(self, request, view):
        user = request.user
        if not (super().has_permission(request, view) and user.has_perm("paie.view_doublepaie")):
            return False
        return request.method in SAFE_METHODS or user.has_perm("paie.gerer_double_paie")


def classeur(nom: str, contenu: bytes) -> HttpResponse:
    reponse = HttpResponse(contenu, content_type=XLSX)
    reponse["Content-Disposition"] = content_disposition_header(True, nom)
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse


class FichierSerializer(serializers.Serializer):
    fichier = serializers.FileField(error_messages={"required": FICHIER_MANQUANT})


class DoubleBase(CalculView):
    permission_classes = [DoublePermission]

    def faire(self, action, *args):
        try:
            return action(*args)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def lire_periode(self, mois: str) -> PeriodePaie:
        filtre = MoisSerializer(data={"mois": mois})
        filtre.is_valid(raise_exception=True)
        periode = self.du_mois(filtre.validated_data["mois"])
        self.faire(double_paie.verifier_mois, periode)
        return periode


class DoubleView(DoubleBase):
    def reponse(self) -> dict:
        double = DoublePaie.objects.select_related("cree_par__agent").first()
        if double is None:
            possibles = [f"{m:%Y-%m}" for m in double_paie.mois_possibles()]
            return {"double": None, "mois_possibles": possibles}
        plage = double_paie.plage()
        officielles = {
            o.periode_id: o
            for o in PaieOfficielle.objects.defer("donnees").select_related("modifie_par__agent")
        }
        periodes = [
            p
            for p in PeriodePaie.objects.prefetch_related("clotures__operation").order_by("mois")
            if p.mois in plage
        ]
        return {
            "double": {
                "premier_mois": f"{double.premier_mois:%Y-%m}",
                "demarree_le": double.date_creation,
                "demarree_par": nom_utilisateur(double.cree_par),
                "verrou": double_paie.verrou(double),
                "annulable": not any(p.etat == "cloturee" for p in periodes),
            },
            "mois_possibles": [],
            "mois": [self.mois(p, officielles.get(p.pk)) for p in periodes],
        }

    @staticmethod
    def mois(periode: PeriodePaie, officielle: PaieOfficielle | None) -> dict:
        return {
            "mois": f"{periode.mois:%Y-%m}",
            "etat": periode.etat,
            "officiel": officielle
            and {
                "importe_le": officielle.date_modification,
                "importe_par": nom_utilisateur(officielle.modifie_par),
                "agents": officielle.agents,
                "net": f"{officielle.net:.2f}",
            },
        }

    def get(self, request):
        return Response(self.faire(self.reponse))

    def post(self, request):
        data = MoisSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        self.faire(double_paie.demarrer, data.validated_data["mois"], request_author(request))
        return Response(self.reponse(), status=status.HTTP_201_CREATED)

    def delete(self, request):
        self.faire(double_paie.annuler, request_author(request))
        return Response(self.reponse())


class ComparaisonView(DoubleBase):
    def get(self, request, mois):
        return Response(self.faire(double_comparaison.comparer, self.lire_periode(mois)))


class ModeleView(DoubleBase):
    def get(self, request, mois):
        periode = self.lire_periode(mois)
        agents = self.faire(double_comparaison.agents_du_mois, periode)
        nom = f"paie-officielle-{periode.mois:%Y-%m}.xlsx"
        return classeur(nom, double_fichier.modele(periode.mois, agents))


class ImportView(DoubleBase):
    http_method_names = ["post", "options"]

    def post(self, request, mois):
        periode = self.lire_periode(mois)
        data = FichierSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        contenu = data.validated_data["fichier"].read()
        try:
            self.faire(double_paie.importer, periode, contenu, request_author(request))
        except double_fichier.FichierInvalide as error:
            raise serializers.ValidationError({"fichier": [str(error)]}) from error
        except double_fichier.FichierErrone as error:
            corps = {
                "nombre": len(error.erreurs),
                "erreurs": error.erreurs[: double_fichier.ERREURS_MAX],
            }
            return Response(corps, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.faire(double_comparaison.comparer, periode))
