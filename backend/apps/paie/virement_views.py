"""The transfers of a month (bank transfer D8 to D20, specs/2026-12-16-bank-transfer).

GET    /api/paie/virements/?mois=YYYY-MM            the totals, who is to pay, who is left out, the
                                                    orders made
POST   /api/paie/virements/                         make an order: mois, agents, montant, as shown
GET    /api/paie/virements/<ordre>/                 the rows of an order
GET    /api/paie/virements/<ordre>/fichiers/<banque>/   the Excel file of a bank
POST   /api/paie/virements/retours/<ligne>/         mark a transfer the bank sent back: motif
DELETE /api/paie/virements/retours/<ligne>/         undo it"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.serializers import nom_utilisateur

from . import virement_fichier, virements
from .calcul_views import CalculView
from .controle_views import XLSX
from .models import LigneVirement, OrdreVirement
from .views import MoisSerializer


class VirementPermission(BasePermission):
    """Reading has its own right; so has each write of the view (D20)."""

    message = "Vous ne pouvez pas accéder aux virements de la paie."

    def has_permission(self, request, view):
        user = request.user
        if not (
            user
            and user.is_authenticated
            and user.has_perm(module_permission("paie"))
            and user.has_perm("paie.view_ordrevirement")
        ):
            return False
        return request.method in SAFE_METHODS or user.has_perm(view.droit)


def ecrire(faire):
    try:
        return faire()
    except DjangoValidationError as error:
        raise serializers.ValidationError(as_drf_errors(error)) from error


class OrdreSerializer(MoisSerializer):
    """What the author read before making the order (D8)."""

    agents = serializers.IntegerField(min_value=0)
    montant = serializers.DecimalField(max_digits=14, decimal_places=2)


def paiement_json(p: virements.Paiement) -> dict:
    return {
        "bulletin": p.bulletin.pk,
        "agent": p.bulletin.agent_id,
        "matricule": p.bulletin.matricule,
        "agent_nom": p.bulletin.nom,
        "montant": f"{p.bulletin.net:.2f}",
    }


def ordres_json(cloture) -> list[dict]:
    """The orders of the month, with the total and the returns of each bank."""
    banques: dict[int, list[dict]] = {}
    groupes = (
        LigneVirement.objects.filter(ordre__cloture=cloture)
        .order_by("banque_code")
        .values("ordre_id", "banque_id", "banque_code", "banque_nom")
        .annotate(
            agents=Count("pk"), total=Sum("montant"),
            retours=Count("pk", filter=Q(retour_le__isnull=False)),
        )
    )  # fmt: skip
    for g in groupes:
        banques.setdefault(g["ordre_id"], []).append({
            "banque": g["banque_id"], "code": g["banque_code"], "nom": g["banque_nom"],
            "agents": g["agents"], "montant": f"{g['total']:.2f}", "retours": g["retours"],
        })  # fmt: skip
    return [
        {
            "id": o.pk, "numero": o.numero, "jour": o.jour, "le": o.date_creation,
            "auteur": nom_utilisateur(o.cree_par), "agents": o.agents,
            "montant": f"{o.montant:.2f}", "banques": banques.get(o.pk, []),
        }
        for o in cloture.ordres.select_related("cree_par__agent")
    ]  # fmt: skip


class VirementView(CalculView):
    permission_classes = [VirementPermission]
    droit = "paie.creer_virement"

    def get(self, request):
        periode = self.periode(request)
        return Response(self.corps(periode))

    def corps(self, periode) -> dict:
        corps = {
            "mois": f"{periode.mois:%Y-%m}",
            "etat": periode.etat,
            "empechement": virements.empechement(periode),
            "etat_du_mois": None,
            "ordres": [],
        }
        cloture = periode.cloture
        if cloture is None or not cloture.fait_foi:
            return corps
        v = virements.lire(cloture)
        a_payer, ecarte = virements.somme(v.a_payer), virements.somme(v.ecartes)
        corps["etat_du_mois"] = {
            "jour": v.jour,
            "net": {"agents": v.agents, "montant": f"{v.total:.2f}"},
            "vire": {"agents": v.vires, "montant": f"{v.vire:.2f}"},
            "a_payer": {"agents": len(v.a_payer), "montant": f"{a_payer:.2f}"},
            "ecarte": {"agents": len(v.ecartes), "montant": f"{ecarte:.2f}"},
            "nuls": v.nuls,
            "banques": [
                {
                    "banque": banque.pk, "code": banque.code, "nom": banque.nom,
                    "agents": len(groupe), "montant": f"{virements.somme(groupe):.2f}",
                }
                for banque, groupe in virements.par_banque(v.a_payer)
            ],
            "virements": [
                {
                    **paiement_json(p), "banque_code": p.compte.banque.code,
                    "numero_compte": p.compte.numero, "avis": p.avis,
                }
                for p in v.a_payer
            ],
            "ecartes": [
                {
                    **paiement_json(p), "motif": p.motif,
                    "motif_libelle": virements.Motif(p.motif).label, "detail": p.detail,
                }
                for p in v.ecartes
            ],
        }  # fmt: skip
        corps["ordres"] = ordres_json(cloture)
        return corps

    def post(self, request):
        serializer = OrdreSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        periode = self.du_mois(data["mois"])
        attendu = (data["agents"], data["montant"])
        ordre = ecrire(lambda: virements.creer(periode, attendu, request_author(request)))
        return Response(
            {"id": ordre.pk, "numero": ordre.numero}, status=status.HTTP_201_CREATED
        )  # fmt: skip


class OrdreView(APIView):
    permission_classes = [VirementPermission]
    http_method_names = ["get", "options"]

    def get(self, request, pk):
        ordre = get_object_or_404(OrdreVirement, pk=pk)
        lignes = ordre.lignes.select_related("retour_par__agent", "bulletin")
        # A return can be undone until the agent is in a new order (D17).
        repayes = set(
            LigneVirement.objects.filter(
                bulletin__cloture=ordre.cloture_id, retour_le=None
            ).values_list("bulletin_id", flat=True)
        )
        return Response({
            "id": ordre.pk,
            "numero": ordre.numero,
            "lignes": [
                {
                    "id": li.pk, "agent": li.bulletin.agent_id, "matricule": li.matricule,
                    "agent_nom": li.nom, "banque": li.banque_id, "banque_code": li.banque_code,
                    "numero_compte": li.numero_compte, "montant": f"{li.montant:.2f}",
                    "retour": {
                        "motif": li.retour_motif, "le": li.retour_le,
                        "par": nom_utilisateur(li.retour_par),
                        "annulable": li.bulletin_id not in repayes,
                    } if li.retour_le else None,
                }
                for li in lignes.defer("bulletin__detail")
            ],
        })  # fmt: skip


class OrdreFichierView(APIView):
    permission_classes = [VirementPermission]
    http_method_names = ["get", "options"]

    def get(self, request, pk, banque):
        ordre = get_object_or_404(
            OrdreVirement.objects.select_related("cloture__periode"), pk=pk
        )  # fmt: skip
        lignes = list(ordre.lignes.filter(banque=banque))
        if not lignes:
            raise Http404
        nom = virement_fichier.nom_fichier(ordre, lignes[0].banque_code)
        reponse = HttpResponse(virement_fichier.classeur(lignes), content_type=XLSX)
        reponse["Content-Disposition"] = content_disposition_header(True, nom)
        reponse["X-Content-Type-Options"] = "nosniff"
        reponse["Cache-Control"] = "private, no-store"
        return reponse


class RetourSerializer(serializers.Serializer):
    motif = serializers.CharField(allow_blank=True, trim_whitespace=False)


class RetourView(APIView):
    permission_classes = [VirementPermission]
    droit = "paie.signaler_retour"
    http_method_names = ["post", "delete", "options"]

    def ligne(self, pk) -> LigneVirement:
        return get_object_or_404(LigneVirement.objects.select_related("ordre__cloture"), pk=pk)

    def post(self, request, pk):
        data = RetourSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        motif, auteur = data.validated_data["motif"], request_author(request)
        ecrire(lambda: virements.signaler_retour(self.ligne(pk), motif, auteur))
        return Response(status=status.HTTP_204_NO_CONTENT)

    def delete(self, request, pk):
        ecrire(lambda: virements.annuler_retour(self.ligne(pk), request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
