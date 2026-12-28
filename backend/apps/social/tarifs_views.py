"""The price lists of the providers (tariff grid D18 to D22).

GET   /api/social/grilles/?prestataire=<id>     its versions, newest first
POST  /api/social/grilles/                      a version, empty or copied (`depart`)
GET   /api/social/grilles/<id>/                 one of them, with its categories
PATCH /api/social/grilles/<id>/                 its date corrected
POST  /api/social/grilles/<id>/annuler/
GET   /api/social/grilles/<id>/tarifs/          its acts by page: q, categorie, page
GET   /api/social/grilles/<id>/comparaison/     what changed since the version before
GET   /api/social/grilles/<id>/excel/           the template, filled with it
GET   /api/social/grilles/modele/?prestataire=  the template, empty
POST  /api/social/grilles/apercu/               what a file would change (multipart)
POST  /api/social/grilles/importer/             the same file, saved, with the preview's empreinte
POST  /api/social/tarifs/                       an act typed by hand
PATCH /api/social/tarifs/<id>/
POST  /api/social/tarifs/<id>/retirer/

Whoever opens Social reads; writing needs the model's own permission.
"""

import re
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.core.classeurs import FichierErrone, FichierInvalide
from apps.core.mixins import request_author
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission, ModelRulesSerializerMixin, as_drf_errors
from apps.validations.serializers import nom_utilisateur

from . import tarifs, tarifs_fichier
from .models import EtatGrille, GrilleTarifaire, OrigineGrille, Prestataire, Tarif
from .views import EcritureSociale


class TarifSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    class Meta:
        model = Tarif
        fields = ["id", "grille", "code", "libelle", "categorie", "prix", "devise"]
        validators = []  # the model's own rules answer, on their field
        extra_kwargs = {
            champ: {"error_messages": dict.fromkeys(("required", "null", "blank"), message)}
            for champ, message in (
                ("code", "Indiquez le code."), ("libelle", "Indiquez le libellé."),
                ("prix", "Indiquez le prix."), ("devise", "Choisissez la devise."),
            )
        }  # fmt: skip


class GrilleSerializer(serializers.ModelSerializer):
    """A version; `dates` in the context gives the starts of the provider's versions in use."""

    fin = serializers.SerializerMethodField()
    en_vigueur = serializers.SerializerMethodField()
    etat_libelle = serializers.CharField(source="get_etat_display")
    origine_libelle = serializers.CharField(source="get_origine_display")
    nombre = serializers.IntegerField()
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = GrilleTarifaire
        fields = ["id", "prestataire", "date_effet", "fin", "en_vigueur", "etat", "etat_libelle",
                  "origine", "origine_libelle", "fichier_nom", "nombre", "auteur",
                  "date_creation"]  # fmt: skip

    def get_fin(self, grille):
        """Its last day, when another version follows."""
        if not grille.en_usage:
            return None
        suivantes = [d for d in self.context["dates"] if d > grille.date_effet]
        return min(suivantes) - timedelta(days=1) if suivantes else None

    def get_en_vigueur(self, grille) -> bool:
        jour, fin = timezone.localdate(), self.get_fin(grille)
        return grille.en_usage and grille.date_effet <= jour and (fin is None or jour <= fin)

    def get_auteur(self, grille) -> str | None:
        return nom_utilisateur(grille.cree_par)


class PrestataireParam(serializers.Serializer):
    prestataire = serializers.PrimaryKeyRelatedField(queryset=Prestataire.objects.all())


class DateSerializer(serializers.Serializer):
    date_effet = serializers.DateField()


class NouvelleSerializer(PrestataireParam, DateSerializer):
    depart = serializers.ChoiceField(choices=["copie", "vide"])


class FichierSerializer(PrestataireParam, DateSerializer):
    fichier = serializers.FileField(
        error_messages={
            "required": "Choisissez le fichier à importer.",
            "empty": "Le fichier est vide.",
        }
    )


class ImportSerializer(FichierSerializer):
    empreinte = serializers.CharField()
    remplacer = serializers.BooleanField(default=False)


class ActesPagination(PageNumberPagination):
    page_size = 50


class Services:
    """What the views calling the services of Social share: the parameters checked, the refusals of
    the rules and of a file answered as those of a form."""

    def faire(self, fonction, *args, **kwargs):
        try:
            return fonction(*args, **kwargs)
        except FichierInvalide as error:
            raise serializers.ValidationError({"fichier": [str(error)]}) from error
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def valider(self, classe, data) -> dict:
        serializer = classe(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class GrilleViewSet(
    Services, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = None
    serializer_class = GrilleSerializer
    queryset = (
        GrilleTarifaire.objects.select_related("prestataire", "cree_par__agent")
        .annotate(nombre=Count("tarifs", filter=Q(tarifs__retire=False)))
        .order_by("-date_effet", "-pk")
    )  # the count drops the model's own order

    def json(self, grilles, prestataire_id: int, **options):
        dates = GrilleTarifaire.objects.filter(
            prestataire=prestataire_id, etat=EtatGrille.EN_USAGE
        ).values_list("date_effet", flat=True)
        return GrilleSerializer(grilles, context={"dates": list(dates)}, **options).data

    def une(self, pk: int) -> dict:
        grille = self.get_queryset().get(pk=pk)
        actes = grille.tarifs.filter(retire=False).exclude(categorie="")
        categories = actes.order_by("categorie").values_list("categorie", flat=True).distinct()
        return {**self.json(grille, grille.prestataire_id), "categories": list(categories)}

    def list(self, request):
        prestataire = self.valider(PrestataireParam, request.query_params)["prestataire"]
        grilles = self.get_queryset().filter(prestataire=prestataire)
        return Response(self.json(grilles, prestataire.pk, many=True))

    def retrieve(self, request, pk=None):
        return Response(self.une(self.get_object().pk))

    def create(self, request):
        data = self.valider(NouvelleSerializer, request.data)
        args = data["prestataire"], data["date_effet"]
        auteur = request_author(request)
        if data["depart"] == "copie":
            grille = self.faire(tarifs.copier, *args, auteur)
        else:
            grille = self.faire(tarifs.creer, *args, OrigineGrille.VIDE, auteur)
        return Response(self.une(grille.pk), status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        date_effet = self.valider(DateSerializer, request.data)["date_effet"]
        grille = self.get_object()
        self.faire(tarifs.changer_date, grille, date_effet, request_author(request))
        return Response(self.une(grille.pk))

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        grille = self.get_object()
        self.faire(tarifs.annuler, grille, request_author(request))
        return Response(self.une(grille.pk))

    @action(detail=True, methods=["get"], url_path="tarifs")
    def actes(self, request, pk=None):
        lignes = self.get_object().tarifs.filter(retire=False).order_by("code")
        if q := request.query_params.get("q", "").strip():
            lignes = lignes.filter(Q(code__icontains=q) | Q(libelle__unaccent__icontains=q))
        if categorie := request.query_params.get("categorie"):
            lignes = lignes.filter(categorie=categorie)
        pagination = ActesPagination()
        page = pagination.paginate_queryset(lignes, request, view=self)
        return pagination.get_paginated_response(TarifSerializer(page, many=True).data)

    @action(detail=True, methods=["get"])
    def comparaison(self, request, pk=None):
        return Response(tarifs.comparaison(self.get_object()))

    @action(detail=True, methods=["get"])
    def excel(self, request, pk=None):
        grille = self.get_object()
        actes = grille.tarifs.filter(retire=False).order_by("code")
        nom = f"{nom_de_fichier(grille.prestataire)}-{grille.date_effet}.xlsx"
        return classeur(nom, tarifs_fichier.modele(grille.prestataire, actes))

    @action(detail=False, methods=["get"])
    def modele(self, request):
        prestataire = self.valider(PrestataireParam, request.query_params)["prestataire"]
        nom = f"{nom_de_fichier(prestataire)}-modele.xlsx"
        return classeur(nom, tarifs_fichier.modele(prestataire))

    @action(detail=False, methods=["post"])
    def apercu(self, request):
        data = self.valider(FichierSerializer, request.data)
        contenu = data["fichier"].read()
        try:
            return Response(
                self.faire(tarifs.apercu, data["prestataire"], data["date_effet"], contenu)
            )
        except FichierErrone as error:
            return Response(error.corps(), status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"])
    def importer(self, request):
        data = self.valider(ImportSerializer, request.data)
        fichier = data["fichier"]
        try:
            grille = self.faire(
                tarifs.importer, data["prestataire"], data["date_effet"], fichier.read(),
                data["empreinte"], request_author(request),
                fichier_nom=fichier.name, remplacer=data["remplacer"],
            )  # fmt: skip
        except FichierErrone as error:
            return Response(error.corps(), status=status.HTTP_400_BAD_REQUEST)
        return Response(self.une(grille.pk), status=status.HTTP_201_CREATED)


def nom_de_fichier(prestataire: Prestataire) -> str:
    return "tarifs-" + re.sub(r"[^A-Za-z0-9_-]+", "-", prestataire.code)


def classeur(nom: str, contenu: bytes) -> HttpResponse:
    response = HttpResponse(
        contenu, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{nom}"'
    return response


class TarifViewSet(EcritureSociale):
    serializer_class = TarifSerializer
    queryset = Tarif.objects.filter(retire=False).select_related("grille__prestataire")

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        """Out of the grid, not of the database (D11)."""
        tarif = self.get_object()
        if not tarif.grille.en_usage:
            raise serializers.ValidationError({"non_field_errors": [tarifs.GRILLE_FIGEE]})
        tarif.retire, tarif.modifie_par = True, request_author(request)
        tarif.save()
        return Response(status=status.HTTP_204_NO_CONTENT)
