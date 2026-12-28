"""The templates and the documents issued (document templates).

GET   /api/editions/modeles/              all of them, with `documents`, how many were issued
POST  /api/editions/modeles/
PATCH /api/editions/modeles/<id>/
GET   /api/editions/modeles/champs/       the fields
POST  /api/editions/modeles/essai/        {titre, corps, signataire}: the PDF for an invented agent
GET   /api/editions/documents/?agent=<id>
POST  /api/editions/documents/            {agent, modele, titre, corps, signataire}
POST  /api/editions/documents/preparer/   {agent, modele}: the texts filled
GET   /api/editions/documents/modeles/    the templates in use, for who issues
GET   /api/editions/documents/<id>/pdf/
POST  /api/editions/documents/<id>/annuler/  {motif}
"""

from django.db.models import Count
from django.utils.text import slugify
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.permissions import HasModuleAccess
from apps.agents.models import Agent
from apps.core.mixins import request_author
from apps.core.pdf import reponse_pdf
from apps.core.serializers import BaseModelSerializer
from apps.formation.views import obligatoires
from apps.referentiels.edition import ModelRulesSerializerMixin
from apps.social.tarifs_views import Services
from apps.social.views import EcritureSociale
from apps.validations.serializers import nom_utilisateur

from . import services
from .champs import CHAMPS
from .models import DocumentEdite, ModeleDocument


class ModeleSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    genre_libelle = serializers.CharField(source="get_genre_display", read_only=True)
    documents = serializers.IntegerField(source="nombre", read_only=True, default=0)

    class Meta:
        model = ModeleDocument
        fields = ["id", "code", "nom", "genre", "genre_libelle", "titre", "corps", "signataire",
                  "actif", "documents"]  # fmt: skip
        validators = []
        extra_kwargs = obligatoires(
            nom="Indiquez le nom.", genre="Choisissez le genre.", corps="Écrivez le texte.",
            signataire="Indiquez qui signe.",
        ) | {
            "code": {
                "validators": [],
                "error_messages": dict.fromkeys(("required", "null", "blank"), "Indiquez le code."),
            }
        }  # fmt: skip

    def validate_code(self, code: str) -> str:
        return code.strip().upper()


class TextesSerializer(serializers.Serializer):
    titre = serializers.CharField(max_length=200, allow_blank=True)
    corps = serializers.CharField(
        max_length=10000, error_messages={"blank": "Écrivez le texte."}, trim_whitespace=False
    )
    signataire = serializers.CharField(
        max_length=200, error_messages={"blank": "Indiquez qui signe."}
    )


class ModeleViewSet(Services, EcritureSociale, mixins.ListModelMixin):
    MODULE = "referentiels"
    # Counting drops the model's own order.
    queryset = ModeleDocument.objects.annotate(nombre=Count("documents")).order_by(
        "genre", "nom", "pk"
    )
    serializer_class = ModeleSerializer

    @action(detail=False)
    def champs(self, request):
        return Response([{"nom": nom, "libelle": c[0], "exemple": c[1]}
                         for nom, c in CHAMPS.items()])  # fmt: skip

    @action(detail=False, methods=["post"])
    def essai(self, request):
        textes = self.valider(TextesSerializer, request.data)
        return reponse_pdf("essai.pdf", self.faire(services.essayer, textes))


class DocumentSerializer(serializers.ModelSerializer):
    modele_nom = serializers.CharField(source="modele.nom")
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = DocumentEdite
        fields = ["id", "numero", "jour", "modele_nom", "titre", "motif_annulation", "auteur"]

    def get_auteur(self, document) -> str | None:
        return nom_utilisateur(document.cree_par) if document.cree_par else None


class ChoixSerializer(serializers.Serializer):
    agent = serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all())
    modele = serializers.PrimaryKeyRelatedField(
        queryset=ModeleDocument.objects.all(),
        error_messages=dict.fromkeys(("required", "null"), "Choisissez le modèle."),
    )


class EditionSerializer(ChoixSerializer, TextesSerializer):
    pass


class MotifSerializer(serializers.Serializer):
    motif = serializers.CharField(required=False, allow_blank=True, default="", max_length=255)


class DocumentPermission(BasePermission):
    """Reading, issuing and cancelling each need the model's own right (D13)."""

    message = "Vous ne pouvez pas ouvrir les documents édités."

    def has_permission(self, request, view):
        droit = {"create": "add", "preparer": "add", "modeles": "add", "annuler": "change"}
        return request.user.has_perm(f"editions.{droit.get(view.action, 'view')}_documentedite")


class DocumentViewSet(Services, viewsets.GenericViewSet):
    permission_classes = [HasModuleAccess("agents"), DocumentPermission]
    queryset = DocumentEdite.objects.select_related("modele", "agent", "cree_par__agent")
    serializer_class = DocumentSerializer

    def list(self, request):
        agent = serializers.IntegerField().run_validation(request.query_params.get("agent"))
        return Response(
            self.get_serializer(self.get_queryset().filter(agent=agent), many=True).data
        )

    def create(self, request):
        data = self.valider(EditionSerializer, request.data)
        modele, agent = data.pop("modele"), data.pop("agent")
        document = self.faire(services.editer, modele, agent, data, request_author(request))
        return Response(self.get_serializer(document).data, status.HTTP_201_CREATED)

    @action(detail=False)
    def modeles(self, request):
        actifs = ModeleDocument.objects.filter(actif=True)
        return Response([
            {"id": m.pk, "nom": m.nom, "genre_libelle": m.get_genre_display()} for m in actifs
        ])  # fmt: skip

    @action(detail=False, methods=["post"])
    def preparer(self, request):
        data = self.valider(ChoixSerializer, request.data)
        return Response(self.faire(services.preparer, data["modele"], data["agent"]))

    @action(detail=True)
    def pdf(self, request, pk=None):
        document = self.get_object()
        return reponse_pdf(f"{slugify(document.numero.replace('/', '-'))}.pdf",
                           services.imprimer(document))  # fmt: skip

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        document = self.faire(services.annuler, self.get_object(), motif, request_author(request))
        return Response(self.get_serializer(document).data)
