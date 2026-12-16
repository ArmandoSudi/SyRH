"""The control report (control report D12, D16 to D18, specs/2026-12-16-control-report).

GET    /api/paie/controle/?mois=YYYY-MM            against the month before, or ?reference=YYYY-MM
GET    /api/paie/controle/pdf/ and excel/          the same rows, with the same filters
POST   /api/paie/controle/justifications/          write or correct the justification of an anomaly
DELETE /api/paie/controle/justifications/<id>/     withdraw it

Filters: ?unite= with the units under it, ?cause= or « anomalies », ?minimum= on the difference of
the net pay, in absolute value."""

from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.agents.models import Agent
from apps.agents.recherche import sous_unites
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import ParametreManquant, UniteOrganisationnelle

from . import controle, controle_fichiers, justifications
from .calcul_views import CalculPermission, CalculView
from .impression_views import reponse_pdf
from .models import CauseEcart, EtatPeriode, JustificationEcart
from .periodes import blocage
from .views import MoisSerializer

ANOMALIES = "anomalies"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ControlePermission(CalculPermission):
    message = "Vous ne pouvez pas voir l'état de contrôle de la paie."


class JustificationPermission(ControlePermission):
    message = "Vous ne pouvez pas justifier un écart de paie."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.has_perm(
            "paie.justifier_ecarts"
        )


class FiltresSerializer(MoisSerializer):
    reference = serializers.CharField(required=False)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    cause = serializers.ChoiceField(
        choices=[*CauseEcart.choices, (ANOMALIES, "Anomalies")], required=False
    )
    minimum = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal(0), required=False
    )

    def validate_reference(self, value):
        return self.validate_mois(value)


def filtrer(lignes: list[dict], filtres: dict) -> list[dict]:
    """D17."""
    if unite := filtres.get("unite"):
        unites = sous_unites(unite.pk)
        lignes = [li for li in lignes if li["unite"] in unites]
    if cause := filtres.get("cause"):
        lignes = [
            li
            for li in lignes
            if any(c["anomalie"] if cause == ANOMALIES else c["code"] == cause
                   for c in li["causes"])
        ]  # fmt: skip
    if minimum := filtres.get("minimum"):
        lignes = [li for li in lignes if abs(Decimal(li["ecart"])) >= minimum]
    return lignes


def avec_unites(lignes: list[dict]) -> list[dict]:
    """Each row with its unit and those above it, for the filter of the screen."""
    parents = dict(UniteOrganisationnelle.objects.values_list("pk", "parent_id"))

    def chaine(unite):
        while unite is not None:
            yield unite
            unite = parents.get(unite)

    return [{**li, "unites": list(chaine(li["unite"]))} for li in lignes]


class ControleView(CalculView):
    permission_classes = [ControlePermission]

    def lire(self, request):
        """The period, the filters and the report."""
        serializer = FiltresSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        filtres = serializer.validated_data
        periode = self.periode(request)
        try:
            return periode, filtres, controle.lire(periode, filtres.get("reference"))
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        except ParametreManquant as error:
            raise serializers.ValidationError({"mois": [str(error)]}) from error

    def get(self, request):
        periode, filtres, lecture = self.lire(request)
        corps = {
            "mois": f"{periode.mois:%Y-%m}",
            "etat": periode.etat,
            "modifiable": not blocage(periode) and lecture.habituelle,
            "habituelle": lecture.habituelle,
            "enregistre": lecture.enregistre,
            "references": [f"{c.periode.mois:%Y-%m}" for c in controle.references(periode)],
            "rapport": None,
        }
        if (rapport := lecture.rapport) is not None:
            corps["rapport"] = {
                **rapport,
                "nombre": len(rapport["agents"]),
                "anomalies": len(controle.anomalies(rapport)),
                "a_justifier": len(controle.a_justifier(rapport)),
                "agents": avec_unites(filtrer(rapport["agents"], filtres)),
            }
        return Response(corps)


class ControleFichierView(ControleView):
    def get(self, request, format_):
        if format_ not in ("pdf", "excel"):
            raise Http404
        periode, filtres, lecture = self.lire(request)
        if lecture.rapport is None:
            raise Http404
        fichier = controle_fichiers.Fichier(
            {**lecture.rapport, "agents": filtrer(lecture.rapport["agents"], filtres)},
            provisoire=periode.etat != EtatPeriode.CLOTUREE,
            filtres=self.libelles(filtres),
        )
        nom = f"etat-de-controle-{periode.mois:%Y-%m}"
        if format_ == "pdf":
            return reponse_pdf(f"{nom}.pdf", fichier.pdf())
        reponse = HttpResponse(fichier.classeur(), content_type=XLSX)
        reponse["Content-Disposition"] = content_disposition_header(True, f"{nom}.xlsx")
        reponse["X-Content-Type-Options"] = "nosniff"
        reponse["Cache-Control"] = "private, no-store"
        return reponse

    @staticmethod
    def libelles(filtres: dict) -> list[str]:
        textes = []
        if unite := filtres.get("unite"):
            textes.append(f"unité : {unite.nom}")
        if cause := filtres.get("cause"):
            textes.append(
                "anomalies seulement" if cause == ANOMALIES
                else f"cause : {CauseEcart(cause).label}"
            )  # fmt: skip
        if minimum := filtres.get("minimum"):
            textes.append(f"écart d'au moins {controle_fichiers.nombre(minimum)} USD")
        return textes


class JustificationSerializer(MoisSerializer):
    agent = serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all())
    cause = serializers.ChoiceField(choices=CauseEcart.choices)
    motif = serializers.CharField(allow_blank=True, trim_whitespace=False)


class JustificationView(CalculView):
    permission_classes = [JustificationPermission]
    http_method_names = ["post", "delete", "options"]

    def ecrire(self, faire):
        try:
            return faire()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        except ParametreManquant as error:
            raise serializers.ValidationError(str(error)) from error

    def post(self, request, pk=None):
        if pk is not None:
            raise Http404
        serializer = JustificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        periode = self.du_mois(data["mois"])
        return Response(
            self.ecrire(
                lambda: justifications.justifier(
                    periode, data["agent"], data["cause"], data["motif"], request_author(request)
                )
            )
        )

    def delete(self, request, pk=None):
        justification = get_object_or_404(
            JustificationEcart.objects.select_related("periode"), pk=pk
        )
        self.ecrire(lambda: justifications.retirer(justification, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
