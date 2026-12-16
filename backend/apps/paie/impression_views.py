"""The payslips as PDF, and their header (payslip D16 to D26, specs/2026-12-16-payslip-pdf).

GET   /api/paie/bulletins/?mois=YYYY-MM            everyone's, in one file
GET   /api/paie/bulletins/<agent>/?mois=YYYY-MM    one agent's
GET   /api/paie/en-tetes/                          the versions of the header, newest first
POST  /api/paie/en-tetes/                          add one (multipart when it has a logo)
PATCH /api/paie/en-tetes/<id>/                     correct one, until a closed month prints it
POST  /api/paie/en-tetes/specimen/                 an invented payslip with the header being typed
"""

from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404, HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.mixins import request_author
from apps.referentiels.edition import ModelPermission, as_drf_errors

from . import bulletin_pdf as pdf
from . import en_tetes, impression
from .calcul_views import CalculPermission, CalculView
from .models import EnTeteBulletin


def reponse_pdf(nom: str, contenu: bytes) -> HttpResponse:
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = content_disposition_header(True, nom)
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse


class ImpressionPermission(CalculPermission):
    message = "Vous ne pouvez pas imprimer les bulletins de paie."


class BulletinsView(CalculView):
    permission_classes = [ImpressionPermission]

    def get(self, request, pk=None):
        periode = self.periode(request)
        try:
            fichier = impression.imprimer(periode, pk)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        if fichier is None:
            raise Http404
        return reponse_pdf(fichier.nom, fichier.contenu)


class EnTeteSerializer(serializers.ModelSerializer):
    """`logo` only says whether the version has its own: the picture is seen on the specimen."""

    logo = serializers.SerializerMethodField()
    correction_refusee = serializers.SerializerMethodField()

    class Meta:
        model = EnTeteBulletin
        fields = ["id", "date_effet", "adresse", "logo", "correction_refusee"]

    def get_logo(self, version) -> bool:
        return bool(version.logo)

    def get_correction_refusee(self, version) -> str:
        return en_tetes.correction_refusee(version, *self.context["verrou"])


class SaisieEnTeteSerializer(serializers.Serializer):
    """What the form sends; the rules and their messages are those of en_tetes.py."""

    date_effet = serializers.DateField(required=False, allow_null=True)
    adresse = serializers.CharField(required=False, allow_blank=True, default="")
    logo = serializers.FileField(required=False, allow_null=True)
    logo_arptc = serializers.BooleanField(required=False, default=False)
    # For the specimen: the version being corrected, whose logo stays unless another is given.
    version = serializers.PrimaryKeyRelatedField(
        queryset=EnTeteBulletin.objects.all(), required=False, allow_null=True
    )


class EnTeteViewSet(viewsets.GenericViewSet):
    MODULE = "paie"
    permission_classes = [ModelPermission]
    serializer_class = EnTeteSerializer
    queryset = EnTeteBulletin.objects.all()
    pagination_class = None

    def get_serializer_context(self):
        return {
            **super().get_serializer_context(),
            "verrou": (list(EnTeteBulletin.objects.all()), en_tetes.dernier_mois_clos()),
        }

    def list(self, request):
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    def lire(self) -> dict:
        saisie = SaisieEnTeteSerializer(data=self.request.data)
        saisie.is_valid(raise_exception=True)
        return saisie.validated_data

    def enregistrer(self, version=None) -> EnTeteBulletin:
        try:
            return en_tetes.enregistrer(self.lire(), request_author(self.request), version)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def create(self, request):
        version = self.enregistrer()
        return Response(self.get_serializer(version).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        return Response(self.get_serializer(self.enregistrer(self.get_object())).data)

    @action(detail=False, methods=["post"])
    def specimen(self, request):
        """Nothing is saved, and the agent does not exist (D19)."""
        data = self.lire()
        try:
            adresse = en_tetes.lire_adresse(data["adresse"])
            logo = en_tetes.lire_logo(data["logo"]) if data.get("logo") else None
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        if logo is None and data.get("version") and not data["logo_arptc"]:
            logo = impression.lire_logo(data["version"])
        jour = timezone.localdate()
        contenu = pdf.produire(
            [SPECIMEN], jour.replace(day=1), pdf.EnTete(adresse, logo), jour, pdf.SPECIMEN
        )
        return reponse_pdf("specimen-bulletin.pdf", contenu)


def _ligne(libelle, libelle_en, quantite, taux, montant) -> pdf.Ligne:
    return pdf.Ligne(libelle, libelle_en, quantite, taux, Decimal(montant))


SPECIMEN = pdf.Bulletin(
    nom="Nom Postnom Prénom",
    matricule="AR/0000/00",
    numero_cnss="0000000000",
    classification="Grade, échelon 1",
    fonction="Fonction",
    date_engagement=None,
    annees=1,
    marie=False,
    enfants=0,
    gains=[_ligne("Salaire de base", "Basic salary", "26 j / d", "10,0000", "260.00")],
    retenues=[_ligne("Cotisation CNSS", "Social security (CNSS)", "", "260,00 × 5\xa0%", "13.00")],
    avantages=[_ligne("Transport", "Transport", "26 j / d", "1,0000", "26.00")],
    base_imposable=Decimal("260.00"),
    base_apres=1,
    total_brut=Decimal("260.00"),
    total_retenues=Decimal("13.00"),
    total_avantages=Decimal("26.00"),
    net=Decimal("273.00"),
)
