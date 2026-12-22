"""« Double paie » (parallel run D13 to D22, specs/2026-12-22-parallel-run).

GET    /api/paie/double/                     the run, its months, what the switch waits for
POST   /api/paie/double/                     start it from ?mois; DELETE cancels it
GET    /api/paie/double/<mois>/              the comparison of a month
GET    /api/paie/double/<mois>/modele/       the Excel template of its official figures
GET    /api/paie/double/<mois>/fichier/pdf/  and excel/: ?unite=, ?poste=, ?etat=a_expliquer
POST   /api/paie/double/<mois>/import/       the filled template: the comparison, or the errors
POST   /api/paie/double/<mois>/explications/ why an item differs, for one or several agents
DELETE /api/paie/double/explications/<id>/   withdraw one
POST   /api/paie/double/bascule/             submit the switch to the circuit

Read by Rémunération, its chef and the Direction RH; written by the first two."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.http import content_disposition_header
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from apps.agents.recherche import sous_unites
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import UniteOrganisationnelle
from apps.validations.serializers import nom_utilisateur

from . import double_bascule, double_comparaison, double_fichier, double_fichiers, double_paie
from .calcul_views import CalculPermission, CalculView
from .controle_views import XLSX, avec_unites
from .impression_views import reponse_pdf
from .models import (
    CauseDouble,
    DoublePaie,
    EtatPeriode,
    ExplicationDouble,
    PaieOfficielle,
    PeriodePaie,
)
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

    def comparaison(self, periode: PeriodePaie) -> dict:
        rapport = self.faire(double_comparaison.comparer, periode)
        return {**rapport, "agents": avec_unites(rapport["agents"])}


class DoubleView(DoubleBase):
    def reponse(self) -> dict:
        double = DoublePaie.objects.select_related("cree_par__agent").first()
        if double is None:
            possibles = [f"{m:%Y-%m}" for m in double_paie.mois_possibles()]
            return {"double": None, "mois_possibles": possibles}
        officielles = {
            o.periode_id: o
            for o in PaieOfficielle.objects.defer("donnees").select_related("modifie_par__agent")
        }
        periodes = double_bascule.mois_de_la_double()
        etats = double_bascule.comparer_clos(periodes)
        verrou = double_paie.verrou(double)
        return {
            "double": {
                "premier_mois": f"{double.premier_mois:%Y-%m}",
                "demarree_le": double.date_creation,
                "demarree_par": nom_utilisateur(double.cree_par),
                "verrou": verrou,
                "annulable": not any(p.etat == EtatPeriode.CLOTUREE for p in periodes),
            },
            "mois_possibles": [],
            "mois": [self.mois(p, officielles.get(p.pk), etats.get(p.pk)) for p in periodes],
            "manques": [] if verrou else double_bascule.manques(periodes, etats),
            "bascule": self.bascule(double),
        }

    @staticmethod
    def bascule(double: DoublePaie) -> dict | None:
        actuelle = double_paie.bascule(double)
        if actuelle is None:
            return None
        operation = actuelle.operation
        rejet = operation.decisions.filter(resultat="rejetee").order_by("pk").last()
        return {
            "operation": operation.pk,
            "mois": f"{actuelle.mois:%Y-%m}",
            "statut": operation.statut,
            "statut_libelle": operation.get_statut_display(),
            "soumise_par": nom_utilisateur(operation.auteur),
            "soumise_le": operation.date_soumission,
            "motif_rejet": rejet.motif if rejet and operation.statut == "rejetee" else "",
            "resume": actuelle.resume,
        }

    @staticmethod
    def mois(periode: PeriodePaie, officielle: PaieOfficielle | None, compare: dict | None) -> dict:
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
            "comparaison": compare,  # of a closed month only: the others change with the files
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
        return Response(self.comparaison(self.lire_periode(mois)))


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
        return Response(self.comparaison(self.lire_periode(mois)))


class FiltresSerializer(serializers.Serializer):
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    poste = serializers.CharField(required=False)
    etat = serializers.ChoiceField(choices=["a_expliquer", "expliques"], required=False)


class DoubleFichierView(DoubleBase):
    """The comparison and its explanations, with the rows of the filters (D13)."""

    def get(self, request, mois, format_):
        if format_ not in ("pdf", "excel"):
            raise Http404
        filtres = FiltresSerializer(data=request.query_params)
        filtres.is_valid(raise_exception=True)
        filtres = filtres.validated_data
        periode = self.lire_periode(mois)
        rapport = self.faire(double_comparaison.comparer, periode)
        if rapport["officiel"] is None:
            raise Http404
        unite, poste, etat = (filtres.get(c) for c in ("unite", "poste", "etat"))
        libelles = {p["poste"]: p["libelle"] for p in rapport["postes"]}
        textes = [
            *([f"unité : {unite.nom}"] if unite else []),
            *([f"rubrique : {libelles.get(poste, poste)}"] if poste else []),
            *([double_fichiers.ETATS[etat]] if etat else []),
        ]
        unites = sous_unites(unite.pk) if unite else None
        fichier = double_fichiers.Fichier(
            double_comparaison.filtrer(rapport, unites, poste or "", etat or ""),
            provisoire=periode.etat != EtatPeriode.CLOTUREE,
            filtres=textes,
        )
        nom = f"double-paie-{periode.mois:%Y-%m}"
        if format_ == "pdf":
            return reponse_pdf(f"{nom}.pdf", fichier.pdf())
        return classeur(f"{nom}.xlsx", fichier.classeur())


class ExplicationSerializer(serializers.Serializer):
    poste = serializers.CharField(max_length=60)
    agents = serializers.ListField(
        child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=5000
    )
    cause = serializers.ChoiceField(choices=CauseDouble.choices)
    motif = serializers.CharField(allow_blank=True, trim_whitespace=False)


class ExplicationsView(DoubleBase):
    http_method_names = ["post", "options"]

    def post(self, request, mois):
        data = ExplicationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        nombre = self.faire(
            double_comparaison.expliquer, self.lire_periode(mois), v["poste"], v["agents"],
            v["cause"], v["motif"], request_author(request),
        )  # fmt: skip
        return Response({"nombre": nombre})


class ExplicationView(DoubleBase):
    http_method_names = ["delete", "options"]

    def delete(self, request, pk):
        explication = get_object_or_404(ExplicationDouble, pk=pk)
        self.faire(double_comparaison.retirer, explication, request_author(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class BasculeView(DoubleBase):
    http_method_names = ["post", "options"]

    def post(self, request):
        bascule = self.faire(double_bascule.soumettre, request_author(request))
        return Response({"operation": bascule.operation_id}, status=status.HTTP_201_CREATED)
