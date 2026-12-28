"""The providers' invoices (invoice entry D10, D11).

GET   /api/social/factures/                by page: q, prestataire, mois (AAAA-MM), etat
POST  /api/social/factures/                a new one, with its file or not (multipart or JSON)
GET   /api/social/factures/<id>/           its header and totals
PATCH /api/social/factures/<id>/           its header corrected
POST  /api/social/factures/<id>/annuler/   motif
POST  /api/social/factures/<id>/importer/  fichier: its lines, replacing those there
GET   /api/social/factures/<id>/lignes/    by page: q
GET   /api/social/factures/<id>/excel/     the template, filled with its lines
GET   /api/social/factures/<id>/controle/  its anomalies by page: anomalie (invoice control D10)
GET   /api/social/factures/<id>/ecarts/    all of them, in Excel
GET   /api/social/factures/modele/?prestataire=
POST  /api/social/lignes-facture/          facture and a line
POST  /api/social/factures/<id>/soumettre/ to the superior (dispute statement D3)
GET   /api/social/factures/<id>/releve/    the statement for the provider, in PDF (D8)
PATCH /api/social/lignes-facture/<id>/decision/  admis (or null) and motif (D1)
PATCH /api/social/lignes-facture/<id>/, POST /api/social/lignes-facture/<id>/retirer/

Whoever opens Social reads; writing needs the model's own permission.
"""

import re
from datetime import datetime

from django.db.models import Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.core.classeurs import FichierErrone
from apps.core.mixins import request_author
from apps.core.pdf import reponse_pdf
from apps.referentiels.edition import ModelPermission
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_utilisateur

from . import controle, factures, factures_fichier, releve_pdf
from .models import FIGEES, Devise, EtatFacture, FactureSoins, LigneFacture, Prestataire
from .tarifs_views import PrestataireParam, Services, classeur

MOIS_INVALIDE = "Indiquez le mois, comme 2026-12."


def requis(message: str) -> dict:
    return dict.fromkeys(("required", "null", "blank", "invalid", "invalid_choice"), message)


class MoisField(serializers.Field):
    """AAAA-MM, kept as the first day of the month."""

    default_error_messages = requis(MOIS_INVALIDE)

    def to_internal_value(self, data):
        try:
            return datetime.strptime(str(data), "%Y-%m").date()
        except ValueError:
            self.fail("invalid")

    def to_representation(self, value):
        return f"{value:%Y-%m}"


class EnteteSerializer(serializers.Serializer):
    prestataire = serializers.PrimaryKeyRelatedField(
        queryset=Prestataire.objects.all(), error_messages=requis("Choisissez le prestataire.")
    )
    numero = serializers.CharField(
        max_length=50, error_messages=requis("Indiquez le numéro de la facture.")
    )
    mois = MoisField()
    date_facture = serializers.DateField(error_messages=requis("Indiquez la date de la facture."))
    devise = serializers.ChoiceField(
        choices=Devise.choices, error_messages=requis("Choisissez la devise.")
    )
    total_annonce = serializers.DecimalField(
        max_digits=14, decimal_places=2, error_messages=requis("Indiquez le total de la facture.")
    )


class FichierSerializer(serializers.Serializer):
    fichier = serializers.FileField(
        error_messages={
            "required": "Choisissez le fichier à importer.",
            "empty": "Le fichier est vide.",
        }
    )


class NouvelleSerializer(EnteteSerializer):
    fichier = serializers.FileField(
        required=False, allow_null=True, error_messages={"empty": "Le fichier est vide."}
    )


class MotifSerializer(serializers.Serializer):
    motif = serializers.CharField(
        max_length=255, error_messages=requis("Indiquez le motif de l'annulation.")
    )


class LigneSaisie(serializers.Serializer):
    numero_bon = serializers.CharField(max_length=30, allow_blank=True, default="")
    patient = serializers.CharField(max_length=310, allow_blank=True, default="")
    date_soins = serializers.DateField(error_messages=requis("Indiquez la date des soins."))
    code = serializers.CharField(max_length=30, allow_blank=True, default="")
    libelle = serializers.CharField(max_length=250, allow_blank=True, default="")
    quantite = serializers.DecimalField(
        max_digits=8, decimal_places=2, error_messages=requis("Indiquez la quantité.")
    )
    prix_unitaire = serializers.DecimalField(
        max_digits=12, decimal_places=2, error_messages=requis("Indiquez le prix unitaire.")
    )
    montant = serializers.DecimalField(
        max_digits=14, decimal_places=2, error_messages=requis("Indiquez le montant.")
    )


class DecisionSerializer(serializers.Serializer):
    admis = serializers.DecimalField(
        max_digits=14, decimal_places=2, allow_null=True,
        error_messages={"required": "Indiquez le montant admis."},
    )  # fmt: skip
    motif = serializers.CharField(max_length=255, allow_blank=True, default="")


class NouvelleLigne(LigneSaisie):
    facture = serializers.PrimaryKeyRelatedField(queryset=FactureSoins.objects.all())


class FactureSerializer(serializers.ModelSerializer):
    prestataire_nom = serializers.CharField(source="prestataire.nom")
    mois = MoisField()
    # Where it stands: saisie, annulee, or the status of its circuit (dispute statement D3).
    etat = serializers.SerializerMethodField()
    etat_libelle = serializers.SerializerMethodField()
    modifiable = serializers.BooleanField(source="en_saisie")
    a_payer = serializers.SerializerMethodField()
    dernier_motif = serializers.SerializerMethodField()
    peut_soumettre = serializers.SerializerMethodField()
    nombre = serializers.IntegerField()
    somme = serializers.DecimalField(max_digits=16, decimal_places=2)
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = FactureSoins
        fields = ["id", "prestataire", "prestataire_nom", "numero", "mois", "date_facture",
                  "devise", "total_annonce", "etat", "etat_libelle", "motif_annulation",
                  "fichier_nom", "nombre", "somme", "auteur", "date_creation", "modifiable",
                  "a_payer", "quote_part", "dernier_motif", "peut_soumettre"]  # fmt: skip

    def get_etat(self, facture) -> str:
        return facture.situation[0]

    def get_etat_libelle(self, facture) -> str:
        return facture.situation[1]

    def get_a_payer(self, facture) -> str | None:
        """Once submitted; before, the control gives it."""
        return f"{facture.a_payer:.2f}" if facture.figee else None

    def get_dernier_motif(self, facture) -> str | None:
        operation = facture.operation
        if operation is None or operation.statut != StatutOperation.REJETEE:
            return None
        rejets = [d.motif for d in operation.decisions.all() if d.resultat == "rejetee"]
        return rejets[-1] if rejets else None

    def get_peut_soumettre(self, facture) -> bool:
        """Only its author submits again a rejected one."""
        user = self.context["request"].user
        return (
            facture.en_saisie
            and user.has_perm("social.change_facturesoins")
            and (facture.operation is None or facture.operation.auteur_id == user.pk)
        )

    def get_auteur(self, facture) -> str | None:
        return nom_utilisateur(facture.cree_par)


class LigneSerializer(serializers.ModelSerializer):
    class Meta:
        model = LigneFacture
        fields = ["id", "rang", *factures.LIGNE, "admis", "motif_admis"]


class FiltresSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    prestataire = serializers.IntegerField(required=False)
    mois = MoisField(required=False)
    etat = serializers.ChoiceField(
        choices=[*EtatFacture.values, *FIGEES, StatutOperation.REJETEE], required=False
    )


class FacturesPagination(PageNumberPagination):
    page_size = 25


class LignesPagination(PageNumberPagination):
    page_size = 50


class FactureViewSet(
    Services, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = FacturesPagination
    serializer_class = FactureSerializer
    queryset = (
        factures.avec_totaux(
            FactureSoins.objects.select_related("prestataire", "cree_par__agent", "operation")
        )
        .prefetch_related("operation__decisions")
        .order_by("-mois", "-pk")
    )  # the count drops the model's own order

    def filter_queryset(self, queryset):
        if self.action != "list":
            return queryset
        filtres = self.valider(FiltresSerializer, self.request.query_params)
        if q := filtres.pop("q", "").strip():
            queryset = queryset.filter(numero__icontains=q)
        etat = filtres.pop("etat", None)
        if etat == EtatFacture.ANNULEE:
            queryset = queryset.filter(etat=etat)
        elif etat:
            operation = {"operation": None} if etat == EtatFacture.SAISIE else {
                "operation__statut": etat}  # fmt: skip
            queryset = queryset.filter(etat=EtatFacture.SAISIE, **operation)
        return queryset.filter(**filtres)

    def json(self, facture) -> dict:
        return self.get_serializer(self.get_queryset().get(pk=facture.pk)).data

    def avec_fichier(self, fonction, *args, **kwargs):
        """The invoice written, or the errors of its file."""
        try:
            facture = self.faire(fonction, *args, **kwargs)
        except FichierErrone as error:
            return Response(error.corps(), status=status.HTTP_400_BAD_REQUEST)
        return Response(self.json(facture), status=status.HTTP_201_CREATED)

    def create(self, request):
        data = self.valider(NouvelleSerializer, request.data)
        fichier = data.pop("fichier", None)
        if fichier is not None:
            data |= {"contenu": fichier.read(), "fichier_nom": fichier.name}
        return self.avec_fichier(factures.creer, request_author(request), **data)

    def partial_update(self, request, pk=None):
        serializer = EnteteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        facture = self.get_object()
        self.faire(factures.corriger, facture, request_author(request), **serializer.validated_data)
        return Response(self.json(facture))

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        facture = self.get_object()
        self.faire(factures.annuler, facture, motif, request_author(request))
        return Response(self.json(facture))

    @action(detail=True, methods=["post"])
    def importer(self, request, pk=None):
        fichier = self.valider(FichierSerializer, request.data)["fichier"]
        return self.avec_fichier(
            factures.importer, self.get_object(), fichier.read(), fichier.name,
            request_author(request),
        )  # fmt: skip

    @action(detail=True, methods=["get"])
    def lignes(self, request, pk=None):
        lignes = self.get_object().lignes.filter(retiree=False).order_by("rang")
        for mot in request.query_params.get("q", "")[:100].split():
            lignes = lignes.filter(
                Q(numero_bon__icontains=mot)
                | Q(patient__unaccent__icontains=mot)
                | Q(code__icontains=mot)
                | Q(libelle__unaccent__icontains=mot)
            )
        pagination = LignesPagination()
        page = pagination.paginate_queryset(lignes, request, view=self)
        return pagination.get_paginated_response(LigneSerializer(page, many=True).data)

    @action(detail=True, methods=["get"])
    def controle(self, request, pk=None):
        """The totals, the anomalies and a page of the lines that have one (invoice control)."""
        fait = controle.controler(self.get_object())
        choisie = request.query_params.get("anomalie")
        lignes = [
            c
            for c in fait.a_montrer
            if not choisie
            or choisie in (code.value for code, _ in c.anomalies)
            or (choisie == controle.DECIDEE and c.ligne.admis is not None)
        ]
        pagination = LignesPagination()
        page = pagination.paginate_queryset(lignes, request, view=self)
        reponse = pagination.get_paginated_response([
            {
                **LigneSerializer(c.ligne).data,
                "bon": c.bon and c.bon.pk,
                "retenu": f"{c.admis:.2f}",
                "conteste": f"{c.conteste:.2f}",
                "anomalies": [
                    {"code": code.value, "libelle": code.label, "message": texte}
                    for code, texte in c.anomalies
                ],
            }
            for c in page
        ])  # fmt: skip
        montants = ("somme", "a_payer", "conteste", "ecart_total")
        reponse.data |= {
            "totaux": {nom: f"{getattr(fait, nom):.2f}" for nom in montants}
            | {"lignes": len(fait.lignes), "en_anomalie": len(fait.en_anomalie)},
            "anomalies": fait.compte(),
            # What the Direction RH will be told, before the submission.
            "approbation": factures.raison_approbation(fait.facture, fait.a_payer),
        }
        return reponse

    @action(detail=True, methods=["post"])
    def soumettre(self, request, pk=None):
        facture = self.faire(factures.soumettre, self.get_object(), request_author(request))
        return Response(self.json(facture))

    @action(detail=True, methods=["get"])
    def releve(self, request, pk=None):
        facture = self.get_object()
        contenu = self.faire(releve_pdf.releve, facture)
        nom = nom_de_fichier(facture.prestataire, f"{facture.numero}-contestations")
        return reponse_pdf(nom.replace(".xlsx", ".pdf"), contenu)

    @action(detail=True, methods=["get"])
    def ecarts(self, request, pk=None):
        facture = self.get_object()
        return classeur(
            nom_de_fichier(facture.prestataire, f"{facture.numero}-ecarts"),
            controle.classeur_des_ecarts(controle.controler(facture)),
        )

    @action(detail=True, methods=["get"])
    def excel(self, request, pk=None):
        facture = self.get_object()
        lignes = facture.lignes.filter(retiree=False).order_by("rang")
        return classeur(
            nom_de_fichier(facture.prestataire, facture.numero),
            factures_fichier.modele(facture.prestataire, lignes),
        )

    @action(detail=False, methods=["get"])
    def modele(self, request):
        prestataire = self.valider(PrestataireParam, request.query_params)["prestataire"]
        return classeur(nom_de_fichier(prestataire, "modele"), factures_fichier.modele(prestataire))


def nom_de_fichier(prestataire: Prestataire, suite: str) -> str:
    return "facture-" + re.sub(r"[^A-Za-z0-9_-]+", "-", f"{prestataire.code}-{suite}") + ".xlsx"


class LigneFactureViewSet(Services, viewsets.GenericViewSet):
    MODULE = "social"
    permission_classes = [ModelPermission]
    queryset = LigneFacture.objects.filter(retiree=False)

    def create(self, request):
        data = self.valider(NouvelleLigne, request.data)
        facture = data.pop("facture")
        ligne = self.faire(factures.ajouter_ligne, facture, request_author(request), **data)
        return Response(LigneSerializer(ligne).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        serializer = LigneSaisie(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        ligne = self.faire(
            factures.corriger_ligne, self.get_object(), request_author(request),
            **serializer.validated_data,
        )  # fmt: skip
        return Response(LigneSerializer(ligne).data)

    @action(detail=True, methods=["patch"])
    def decision(self, request, pk=None):
        data = self.valider(DecisionSerializer, request.data)
        ligne = self.faire(
            factures.decider_ligne, self.get_object(), data["admis"], data["motif"],
            request_author(request),
        )  # fmt: skip
        return Response(LigneSerializer(ligne).data)

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        self.faire(factures.retirer_ligne, self.get_object(), request_author(request))
        return Response(status=status.HTTP_204_NO_CONTENT)
