"""The list builder.

GET   /api/listes/sources/     the sources, the columns open to the reader, the standard lists
GET   /api/listes/valeurs/     ?source=&colonne=&jour=&du=&au=: the values of a column of choices
POST  /api/listes/apercu/      {definition, jour, du, au}: the total and the first rows
POST  /api/listes/export/      `demande`, the same as JSON with {format, titre}: a file
GET   /api/listes/             the lists saved by the reader, and those shared
POST  /api/listes/             {nom, definition, partagee}
PATCH /api/listes/<id>/        by its author
POST  /api/listes/<id>/retirer/
"""

import json

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.permissions import HasModuleAccess
from apps.core.mixins import request_author
from apps.core.pdf import reponse_pdf
from apps.referentiels.edition import as_drf_errors
from apps.social.tarifs_views import Services, classeur
from apps.validations.serializers import nom_utilisateur

from . import moteur
from .models import ListeEnregistree
from .sources import SOURCES, STANDARDS, Demande, Nature

APERCU_MAX = 100
PERIODE = "La fin précède le début."
PAS_AUTEUR = "Seul son auteur modifie une liste enregistrée."


class QuandSerializer(serializers.Serializer):
    jour = serializers.DateField(required=False)
    du = serializers.DateField(required=False)
    au = serializers.DateField(required=False)

    def validate(self, attrs):
        jour = timezone.localdate()
        attrs = {"jour": jour, "du": jour.replace(day=1), "au": jour} | attrs
        if attrs["au"] < attrs["du"]:
            raise serializers.ValidationError({"au": [PERIODE]})
        return attrs


class LectureSerializer(QuandSerializer):
    definition = serializers.JSONField()

    def validate(self, attrs):
        attrs = super().validate(attrs)
        attrs["definition"] = verifiee(attrs["definition"], self.context["user"])
        return attrs


class ExportSerializer(LectureSerializer):
    format = serializers.ChoiceField(choices=["excel", "pdf"])
    titre = serializers.CharField(max_length=120, required=False, allow_blank=True)


class ValeursSerializer(QuandSerializer):
    source = serializers.ChoiceField(choices=list(SOURCES))
    colonne = serializers.CharField()


def verifiee(definition, user) -> dict:
    try:
        return moteur.verifier(definition, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError(as_drf_errors(error)) from error


def _demande(attrs: dict) -> Demande:
    return Demande(attrs["jour"], attrs["du"], attrs["au"])


class ListeSerializer(serializers.ModelSerializer):
    """`definition` is what the reader may open, or None (D8)."""

    mienne = serializers.SerializerMethodField()
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = ListeEnregistree
        fields = ["id", "nom", "definition", "partagee", "mienne", "auteur"]
        extra_kwargs = {
            "nom": {"error_messages": dict.fromkeys(("required", "blank"), "Indiquez le nom.")}
        }

    def validate_definition(self, definition):
        return verifiee(definition, self.context["request"].user)

    def get_mienne(self, liste) -> bool:
        return liste.cree_par_id == self.context["request"].user.pk

    def get_auteur(self, liste) -> str | None:
        return nom_utilisateur(liste.cree_par) if liste.cree_par else None


class ListeViewSet(Services, viewsets.GenericViewSet):
    permission_classes = [HasModuleAccess("agents")]
    serializer_class = ListeSerializer

    def get_queryset(self):
        return ListeEnregistree.objects.filter(
            Q(cree_par=self.request.user) | Q(partagee=True), retiree=False
        ).select_related("cree_par__agent")

    def lire(self, classe, data) -> dict:
        serializer = classe(data=data, context={"user": self.request.user})
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def list(self, request):
        ouvertes = []
        for liste in self.get_queryset():
            try:
                liste.definition = moteur.verifier(liste.definition, request.user)
            except DjangoValidationError:
                continue
            ouvertes.append(liste)
        return Response(self.get_serializer(ouvertes, many=True).data)

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auteur = request_author(request)
        serializer.save(cree_par=auteur, modifie_par=auteur)
        return Response(serializer.data, status.HTTP_201_CREATED)

    def mienne(self) -> ListeEnregistree:
        liste = self.get_object()
        if liste.cree_par_id != self.request.user.pk:
            raise PermissionDenied(PAS_AUTEUR)
        return liste

    def partial_update(self, request, pk=None):
        serializer = self.get_serializer(self.mienne(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(modifie_par=request_author(request))
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        liste = self.mienne()
        liste.retiree, liste.modifie_par = True, request_author(request)
        liste.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False)
    def sources(self, request):
        return Response({
            "sources": [
                {
                    "cle": s.cle, "libelle": s.libelle, "periode": s.periode,
                    "colonnes": [{"cle": c.cle, "libelle": c.libelle, "nature": c.nature}
                                 for c in s.permises(request.user).values()],
                }
                for s in SOURCES.values()
            ],
            "standards": STANDARDS,
        })  # fmt: skip

    @action(detail=False)
    def valeurs(self, request):
        lu = self.valider(ValeursSerializer, request.query_params)
        source = SOURCES[lu["source"]]
        colonne = source.permises(request.user).get(lu["colonne"])
        if colonne is None or colonne.nature != Nature.CHOIX:
            message = moteur.COLONNE_REFUSEE.format(cle=lu["colonne"])
            raise serializers.ValidationError({"colonne": [message]})
        return Response(moteur.valeurs(source, colonne, _demande(lu)))

    @action(detail=False, methods=["post"])
    def apercu(self, request):
        lu = self.lire(LectureSerializer, request.data)
        resultat = moteur.executer(lu["definition"], _demande(lu))
        return Response({
            "total": len(resultat.lignes),
            "colonnes": [{"cle": c.cle, "libelle": c.libelle, "nature": c.nature}
                         for c in resultat.colonnes],
            "lignes": [[moteur.ecrire(v) for v in ligne]
                       for ligne in resultat.lignes[:APERCU_MAX]],
        })  # fmt: skip

    @action(detail=False, methods=["post"])
    def export(self, request):
        try:
            data = json.loads(request.data.get("demande", ""))
        except (TypeError, ValueError):
            raise serializers.ValidationError({"demande": ["La demande est illisible."]}) from None
        lu = self.lire(ExportSerializer, data)
        demande = _demande(lu)
        resultat = moteur.executer(lu["definition"], demande)
        titre = lu.get("titre") or resultat.source.libelle
        nom = f"{slugify(titre) or 'liste'}-{timezone.localdate().isoformat()}"
        if lu["format"] == "excel":
            contenu = moteur.excel(titre, lu["definition"], demande, resultat)
            return classeur(f"{nom}.xlsx", contenu)
        contenu = self.faire(moteur.pdf, titre, lu["definition"], demande, resultat)
        return reponse_pdf(f"{nom}.pdf", contenu)
