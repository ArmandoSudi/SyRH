"""« États et déclarations »: the registers and the returns of a month (registers D1, D15 to D17,
specs/2026-12-17-registers-and-returns).

GET /api/paie/etats/                          the documents, and the months that have figures
GET /api/paie/etats/<code>/?mois=YYYY-MM      one, as tables; &banque=<id> for a bank's
GET /api/paie/etats/<code>/pdf/ and excel/    its files"""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404, HttpResponse
from django.utils.http import content_disposition_header
from rest_framework import serializers
from rest_framework.response import Response

from apps.referentiels.edition import as_drf_errors
from apps.validations.models import StatutOperation

from . import documents, etats_fichiers
from .calcul_views import CalculPermission, CalculView
from .controle_views import XLSX
from .etats import Etat
from .impression_views import reponse_pdf
from .models import PeriodePaie


class EtatPermission(CalculPermission):
    message = "Vous ne pouvez pas voir les états et déclarations de la paie."


def simple(valeur):
    if isinstance(valeur, Decimal):
        return f"{valeur:.2f}"
    return f"{valeur:%Y-%m}" if isinstance(valeur, date) else valeur


class BanqueSerializer(serializers.Serializer):
    banque = serializers.IntegerField(
        required=False, error_messages={"invalid": documents.BANQUE_INCONNUE}
    )


class EtatsView(CalculView):
    permission_classes = [EtatPermission]

    def get(self, request):
        periodes = PeriodePaie.objects.prefetch_related("clotures__operation").order_by("-mois")
        return Response({
            "etats": [
                {"code": code, "libelle": m.libelle, "declaration": m.declaration,
                 "par_banque": m.par_banque}
                for code, m in documents.MODELES.items()
            ],
            "mois": [
                {"mois": f"{p.mois:%Y-%m}",
                 "provisoire": p.cloture.operation.statut != StatutOperation.VALIDEE}
                for p in periodes
                if p.cloture is not None and p.cloture.fait_foi
            ],
        })  # fmt: skip


class EtatView(CalculView):
    permission_classes = [EtatPermission]

    def dresser(self, request, code: str) -> tuple[Etat, list]:
        if code not in documents.MODELES:
            raise Http404
        filtre = BanqueSerializer(data=request.query_params)
        filtre.is_valid(raise_exception=True)
        try:
            return documents.dresser(
                code, self.periode(request), filtre.validated_data.get("banque")
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def get(self, request, code):
        etat, banques = self.dresser(request, code)
        return Response({
            "code": code,
            "banques": [{"id": b.pk, "libelle": f"{b.code} — {b.nom}"} for b in banques],
            "fichier": etat.fichier,
            "libelle": etat.libelle,
            "mois": f"{etat.mois:%Y-%m}",
            "provisoire": not etat.officiel,
            "avis": etat.avis,
            "tableaux": [
                {
                    "titre": t.titre,
                    "colonnes": [{"libelle": c.libelle, "genre": c.genre} for c in t.colonnes],
                    "rangs": [
                        {"genre": r.genre, "valeurs": [simple(v) for v in r.valeurs]}
                        for r in t.rangs
                    ],
                }
                for t in etat.tableaux
            ],
        })  # fmt: skip


class EtatFichierView(EtatView):
    def get(self, request, code, format_):
        if format_ not in ("pdf", "excel"):
            raise Http404
        etat, _ = self.dresser(request, code)
        if format_ == "pdf":
            return reponse_pdf(etats_fichiers.nom(etat, "pdf"), etats_fichiers.pdf(etat))
        reponse = HttpResponse(etats_fichiers.excel(etat), content_type=XLSX)
        nom = etats_fichiers.nom(etat, "xlsx")
        reponse["Content-Disposition"] = content_disposition_header(True, nom)
        reponse["X-Content-Type-Options"] = "nosniff"
        reponse["Cache-Control"] = "private, no-store"
        return reponse
