"""The interns' register (interns D1 to D9, D19).

GET   /api/stagiaires/                              the internships, filtered and paginated
POST  /api/stagiaires/                              an intern and their first internship (`stage`),
                                                    submitted at once with `soumettre`
GET   /api/stagiaires/doublons/?nom=&date_naissance=  the interns already registered (D4)
GET   /api/stagiaires/etablissements/               the schools already used (D3)
GET   /api/stagiaires/primes/?mois=YYYY-MM          the month's allowances (D16)
GET   /api/stagiaires/primes/export/                the same as an .xlsx
GET   /api/stagiaires/<id>/engagement/              what fills in « Engager un agent » (D17)
GET   /api/stagiaires/<id>/                         an intern with their internships
PATCH /api/stagiaires/<id>/                         correct their identity, phone or email (D5)
POST  /api/stagiaires/<id>/stages/                  another internship
PATCH /api/stagiaires/<id>/stages/<id>/             correct a draft or rejected one
POST  .../stages/<id>/changements/                  a new last day, submitted at once (D6)
PATCH .../stages/<id>/changements/<id>/             correct the last rejected one, submitted again
POST  .../stages/<id>/annulation/                   cancel a validated internship (D7)
POST  .../stages/<id>/attestation/                  its certificate, issued once (D14)
GET   /api/stagiaires/<id>/documents/<id>/fichier/  the decrypted file (D11)
POST  /api/stagiaires/<id>/documents/               add one (multipart: titre, fichier)
POST  /api/stagiaires/<id>/documents/<id>/retrait/  withdraw a wrong one, with a reason

Whoever opens Agents reads; the allowances come with view_primes, the phone and email with
view_contact_stagiaire, the documents with view_documentstagiaire: for everyone else the keys
are absent.
"""

from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.agents.absence_views import AbsencePagination, drf
from apps.agents.conge_views import PlanningSerializer
from apps.agents.document_views import reponse_fichier
from apps.agents.import_views import XLSX
from apps.agents.recherche import TAILLE_MAX, sans_accents, sous_unites
from apps.agents.serializers import derniers_motifs, operation_json
from apps.core.mixins import request_author
from apps.referentiels.models import TypeStage, UniteOrganisationnelle
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import services
from .models import ChangementStage, DocumentStagiaire, Stage, Stagiaire, StatutStage
from .primes import classeur, primes

REFUS = "Vous ne pouvez pas modifier le registre des stagiaires."
REFUS_LECTURE = "Vous ne pouvez pas consulter le registre des stagiaires."
CONTACT = "stagiaires.view_contact_stagiaire"
DOCUMENTS = "stagiaires.view_documentstagiaire"
PRIMES = "stagiaires.view_primes"
LIEES = ("stagiaire", "type", "unite", "encadreur", "operation", "annule_par__agent",
         "attestation_par__agent")  # fmt: skip


class StagiairePermission(BasePermission):
    """D5, D19. The Direction RH corrects an identity without keeping the register."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = REFUS_LECTURE
            return False
        if request.method == "GET":
            droit = {
                "fichier": DOCUMENTS,
                "primes": PRIMES,
                "primes_export": PRIMES,
                "engagement": "agents.add_agent",
            }.get(view.action)
            return droit is None or user.has_perm(droit)
        self.message = REFUS
        if view.action == "partial_update" and user.has_perm("stagiaires.corriger_identite"):
            return True
        droit = {
            "create": "add_stagiaire",
            "partial_update": "change_stagiaire",
            "ajouter": "add_stage",
            "deposer": "add_documentstagiaire",
            "retrait": "change_documentstagiaire",
        }.get(view.action, "change_stage")
        return user.has_perm(f"stagiaires.{droit}")


class StagiaireWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stagiaire
        fields = [*services.IDENTITE, *services.CONTACT]


class StageWriteSerializer(serializers.ModelSerializer):
    soumettre = serializers.BooleanField(default=False, write_only=True)

    class Meta:
        model = Stage
        fields = ["type", "etablissement", "filiere", "unite", "encadreur", "date_debut",
                  "date_fin", "prime", "soumettre"]  # fmt: skip
        validators = []


class ChangementWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChangementStage
        fields = ["date_fin", "motif"]


class DepotSerializer(serializers.Serializer):
    titre = serializers.CharField(max_length=150)
    fichier = serializers.FileField(allow_empty_file=True)


class DoublonsSerializer(serializers.Serializer):
    nom = serializers.CharField()
    date_naissance = serializers.DateField()


class FiltreSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    etablissement = serializers.CharField(required=False, allow_blank=True, max_length=150)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    type = serializers.PrimaryKeyRelatedField(queryset=TypeStage.objects.all(), required=False)
    statut = serializers.ChoiceField(choices=StatutStage.choices, required=False)
    taille = serializers.IntegerField(required=False, min_value=1, max_value=TAILLE_MAX)


def stage_json(stage: Stage, user, motifs=None) -> dict:
    """An internship from complets(); the allowance only for those who read it (D19)."""
    data = {
        "id": stage.pk,
        "stagiaire": stage.stagiaire_id,
        "stagiaire_nom": str(stage.stagiaire),
        "type": stage.type_id,
        "type_nom": stage.type.nom,
        "etablissement": stage.etablissement,
        "filiere": stage.filiere,
        "unite": stage.unite_id,
        "unite_nom": stage.unite.nom,
        "encadreur": {
            "id": stage.encadreur_id,
            "matricule": stage.encadreur.matricule,
            "nom": nom_agent(stage.encadreur),
        },
        "date_debut": stage.date_debut,
        "date_fin": stage.date_fin,
        "fin": stage.fin,
        "statut": stage.statut,
        "statut_libelle": StatutStage(stage.statut).label,
        "date_annulation": stage.date_annulation,
        "motif_annulation": stage.motif_annulation,
        "annule_par_nom": nom_utilisateur(stage.annule_par),
        "numero_attestation": stage.numero_attestation,
        "date_attestation": stage.date_attestation,
        "attestation_par_nom": nom_utilisateur(stage.attestation_par),
        "operation": operation_json(stage, motifs),
    }
    if user.has_perm(PRIMES):
        data["prime"] = None if stage.prime is None else str(stage.prime)
    return data


def stagiaire_json(stagiaire: Stagiaire, user) -> dict:
    """D10: the intern's page."""
    stages = list(
        stagiaire.stages.complets()
        .select_related(*LIEES)
        .prefetch_related("changements__operation", "changements__cree_par__agent")
    )
    changements = [c for stage in stages for c in stage.changements.all()]
    motifs = derniers_motifs([row.operation_id for row in (*stages, *changements)])
    data = {
        "id": stagiaire.pk,
        "nom_complet": str(stagiaire),
        **{name: getattr(stagiaire, name) for name in services.IDENTITE},
        "agent": None,
        # Whether only the chef or the Direction RH corrects the identity (D5).
        "identite_fixe": any(
            stage.statut not in (StatutStage.BROUILLON, StatutStage.REJETE) for stage in stages
        ),
        "stages": [
            {
                **stage_json(stage, user, motifs),
                "changements": [
                    {
                        "id": c.pk,
                        "date_fin": c.date_fin,
                        "motif": c.motif,
                        "auteur_nom": nom_utilisateur(c.cree_par),
                        "date_creation": c.date_creation,
                        "operation": operation_json(c, motifs),
                    }
                    for c in stage.changements.all()
                ],
            }
            for stage in stages
        ],
    }
    if stagiaire.agent_id:
        data["agent"] = {"id": stagiaire.agent_id, "matricule": stagiaire.agent.matricule}
    if user.has_perm(CONTACT):
        data |= {name: getattr(stagiaire, name) for name in services.CONTACT}
    if user.has_perm(DOCUMENTS):
        data["documents"] = [
            {
                "id": d.pk,
                "titre": d.titre,
                "nom_original": d.nom_original,
                "type_mime": d.type_mime,
                "taille": d.taille,
                "date_creation": d.date_creation,
                "cree_par_nom": nom_utilisateur(d.cree_par),
                "retire": d.retire,
                "motif_retrait": d.motif_retrait,
                "date_retrait": d.date_retrait,
                "retire_par_nom": nom_utilisateur(d.retire_par),
            }
            for d in stagiaire.documents.select_related("cree_par__agent", "retire_par__agent")
        ]
    return data


def rechercher(filtres: dict):
    """D9: the internships, newest first."""
    rows = Stage.objects.complets().select_related(*LIEES)
    for word in sans_accents(filtres.get("q") or "").split():
        rows = rows.filter(
            Q(stagiaire__nom__unaccent__icontains=word)
            | Q(stagiaire__postnom__unaccent__icontains=word)
            | Q(stagiaire__prenom__unaccent__icontains=word)
        )
    for word in sans_accents(filtres.get("etablissement") or "").split():
        rows = rows.filter(etablissement__unaccent__icontains=word)
    if filtres.get("unite"):
        rows = rows.filter(unite_id__in=sous_unites(filtres["unite"].pk))
    if filtres.get("type"):
        rows = rows.filter(type=filtres["type"])
    if filtres.get("statut"):
        rows = rows.filter(statut=filtres["statut"])
    return rows


class StagiaireViewSet(viewsets.ViewSet):
    permission_classes = [StagiairePermission]

    def stagiaire(self) -> Stagiaire:
        return get_object_or_404(Stagiaire.objects.select_related("agent"), pk=self.kwargs["pk"])

    def stage(self) -> Stage:
        return get_object_or_404(Stage, pk=self.kwargs["stage_pk"], stagiaire_id=self.kwargs["pk"])

    def fiche(self, stagiaire_id: int, code=status.HTTP_200_OK) -> Response:
        """Every write answers with the intern's page."""
        stagiaire = Stagiaire.objects.select_related("agent").get(pk=stagiaire_id)
        return Response(stagiaire_json(stagiaire, self.request.user), status=code)

    def faire(self, action, *args, code=status.HTTP_200_OK, **kwargs) -> Response:
        try:
            row = action(*args, **kwargs)
        except DjangoValidationError as error:
            raise drf(error) from error
        return self.fiche(self.kwargs.get("pk") or row.pk, code)

    def list(self, request):
        params = FiltreSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        paginator = AbsencePagination()
        page = paginator.paginate_queryset(rechercher(params.validated_data), request, view=self)
        motifs = derniers_motifs([row.operation_id for row in page])
        return paginator.get_paginated_response(
            [stage_json(row, request.user, motifs) for row in page]
        )

    def create(self, request):
        personne = StagiaireWriteSerializer(data=request.data)
        stage = StageWriteSerializer(data=request.data.get("stage") or {})
        valides = [personne.is_valid(), stage.is_valid()]
        if not all(valides):
            raise serializers.ValidationError({**personne.errors, **stage.errors})
        data = dict(stage.validated_data)
        soumettre = data.pop("soumettre")
        return self.faire(services.ajouter_stagiaire, personne.validated_data, data,
                          request_author(request), soumettre,
                          code=status.HTTP_201_CREATED)  # fmt: skip

    def retrieve(self, request, pk=None):
        return Response(stagiaire_json(self.stagiaire(), request.user))

    def partial_update(self, request, pk=None):
        stagiaire = self.stagiaire()
        data = StagiaireWriteSerializer(stagiaire, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        return self.faire(services.corriger_identite, stagiaire, data.validated_data,
                          request_author(request))  # fmt: skip

    def ajouter(self, request, pk=None):
        stagiaire = self.stagiaire()
        form = StageWriteSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        soumettre = data.pop("soumettre")
        return self.faire(services.ajouter_stage, stagiaire, data, request_author(request),
                          soumettre, code=status.HTTP_201_CREATED)  # fmt: skip

    def corriger(self, request, pk=None, stage_pk=None):
        stage = self.stage()
        form = StageWriteSerializer(stage, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        soumettre = data.pop("soumettre", False)
        return self.faire(services.corriger_stage, stage, data, request_author(request), soumettre)

    def changement(self, request, pk=None, stage_pk=None, changement_pk=None):
        stage = self.stage()
        ancien = None
        if changement_pk is not None:
            ancien = get_object_or_404(ChangementStage, pk=changement_pk, stage=stage)
        form = ChangementWriteSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return self.faire(services.changer_fin, stage, auteur=request_author(request),
                          changement=ancien, **form.validated_data)  # fmt: skip

    def annulation(self, request, pk=None, stage_pk=None):
        return self.faire(services.annuler, self.stage(),
                          request.data.get("motif_annulation", ""),
                          request_author(request))  # fmt: skip

    def attestation(self, request, pk=None, stage_pk=None):
        return self.faire(services.attester, self.stage(), request_author(request))

    def document(self) -> DocumentStagiaire:
        return get_object_or_404(
            DocumentStagiaire, pk=self.kwargs["document_pk"], stagiaire_id=self.kwargs["pk"]
        )

    def deposer(self, request, pk=None):
        stagiaire = self.stagiaire()
        form = DepotSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return self.faire(services.deposer, stagiaire, auteur=request_author(request),
                          code=status.HTTP_201_CREATED, **form.validated_data)  # fmt: skip

    def fichier(self, request, pk=None, document_pk=None):
        return reponse_fichier(self.document(), request)

    def retrait(self, request, pk=None, document_pk=None):
        motif = request.data.get("motif", "")
        return self.faire(self.document().retirer, motif, request_author(request))

    def doublons(self, request):
        params = DoublonsSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        nom: str = params.validated_data["nom"]
        naissance: date = params.validated_data["date_naissance"]
        rows = services.doublons(nom, naissance).prefetch_related("stages")
        return Response([
            {"id": row.pk, "nom": str(row), "date_naissance": row.date_naissance,
             "lieu_naissance": row.lieu_naissance, "stages": len(row.stages.all())}
            for row in rows
        ])  # fmt: skip

    def primes_du_mois(self, request) -> dict:
        params = PlanningSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        return primes(params.validated_data.get("mois") or timezone.localdate().replace(day=1))

    def primes(self, request):
        return Response(self.primes_du_mois(request))

    def primes_export(self, request):
        data = self.primes_du_mois(request)
        response = HttpResponse(classeur(data), content_type=XLSX)
        nom = f"primes-de-stage-{data['mois']}.xlsx"
        response["Content-Disposition"] = f'attachment; filename="{nom}"'
        return response

    def engagement(self, request, pk=None):
        """D17, D19: the phone and email go to whoever may hire."""
        stagiaire = self.stagiaire()
        refus = services.refus_engagement(stagiaire)
        if refus:
            raise serializers.ValidationError(refus)
        champs = (*services.IDENTITE, *services.CONTACT)
        return Response({
            "id": stagiaire.pk,
            "nom_complet": str(stagiaire),
            **{name: getattr(stagiaire, name) for name in champs},
            "dernier_jour": services.derniere_fin(stagiaire),
        })  # fmt: skip

    def etablissements(self, request):
        noms = Stage.objects.order_by("etablissement").values_list("etablissement", flat=True)
        return Response(list(noms.distinct()))
