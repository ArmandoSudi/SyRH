"""The API both registers share (interns D1 to D11, D19). Under /api/stagiaires/ and
/api/journaliers/, with the period's name in the plural (« stages », « engagements »):

GET   /                             the periods, filtered and paginated
POST  /                             a person and their first period, submitted at once with
                                    `soumettre`
GET   /doublons/?nom=&date_naissance=  the people already registered (D4)
GET   /<id>/                        a person with their periods
PATCH /<id>/                        correct their identity, phone or email (D5)
GET   /<id>/engagement/             what fills in « Engager un agent » (D17)
POST  /<id>/<periodes>/             another period
PATCH /<id>/<periodes>/<id>/        correct a draft or rejected one
POST  .../changements/              a new last day, submitted at once (D6)
PATCH .../changements/<id>/         correct the last rejected one, submitted again
POST  .../annulation/               cancel a validated period (D7)
POST  /<id>/documents/              add a document (multipart: titre, fichier) (D11)
GET   /<id>/documents/<id>/fichier/ the decrypted file
POST  /<id>/documents/<id>/retrait/ withdraw a wrong one, with a reason

Whoever opens Agents reads. The phone and email come with view_contact_<person>, the documents
with their view permission: for everyone else the keys are absent.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import path
from rest_framework import serializers, status, viewsets
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.agents.absence_views import AbsencePagination, drf
from apps.agents.document_views import reponse_fichier
from apps.agents.recherche import TAILLE_MAX, sans_accents, sous_unites
from apps.agents.serializers import derniers_motifs, operation_json
from apps.core.mixins import request_author
from apps.referentiels.models import UniteOrganisationnelle
from apps.validations.serializers import nom_utilisateur

from .models import Periode, Personne, StatutPeriode
from .services import CONTACT, IDENTITE, Registre


class RegistrePermission(BasePermission):
    """D5, D19. The Direction RH corrects an identity without keeping the register."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = view.REFUS_LECTURE
            return False
        app = view.registre.app
        if request.method == "GET":
            droit = {
                "fichier": view.droit("view", "document"),
                "engagement": "agents.add_agent",
                **view.LECTURE,
            }.get(view.action)
            return droit is None or user.has_perm(droit)
        self.message = view.REFUS
        if view.action == "partial_update" and user.has_perm(f"{app}.corriger_identite"):
            return True
        droit = {
            "create": view.droit("add", "personne"),
            "partial_update": view.droit("change", "personne"),
            "ajouter": view.droit("add", "periode"),
            "deposer": view.droit("add", "document"),
            "retrait": view.droit("change", "document"),
            **view.ECRITURE,
        }.get(view.action, view.droit("change", "periode"))
        return user.has_perm(droit)


class DepotSerializer(serializers.Serializer):
    titre = serializers.CharField(max_length=150)
    fichier = serializers.FileField(allow_empty_file=True)


class DoublonsSerializer(serializers.Serializer):
    nom = serializers.CharField()
    date_naissance = serializers.DateField()


class ChangementSerializer(serializers.Serializer):
    date_fin = serializers.DateField()
    motif = serializers.CharField()


class EnvoiSerializer(serializers.Serializer):
    soumettre = serializers.BooleanField(default=False)


class FiltreSerializer(serializers.Serializer):
    """A register adds its own filters."""

    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    statut = serializers.ChoiceField(choices=StatutPeriode.choices, required=False)
    taille = serializers.IntegerField(required=False, min_value=1, max_value=TAILLE_MAX)


def formulaire(modele, champs) -> type[serializers.ModelSerializer]:
    """The fields typed for a person or a period; the models hold the rules."""
    meta = type("Meta", (), {"model": modele, "fields": [*champs], "validators": []})
    return type(f"{modele.__name__}WriteSerializer", (serializers.ModelSerializer,), {"Meta": meta})


def mots(rows, champs: tuple[str, ...], texte: str | None):
    """The rows with each word typed in one of the fields, case and accents ignored."""
    for mot in sans_accents(texte or "").split():
        filtre = Q()
        for champ in champs:
            filtre |= Q(**{f"{champ}__unaccent__icontains": mot})
        rows = rows.filter(filtre)
    return rows


def a_soumettre(data) -> bool:
    envoi = EnvoiSerializer(data=data)
    envoi.is_valid(raise_exception=True)
    return envoi.validated_data["soumettre"]


def document_json(document) -> dict:
    return {
        "id": document.pk,
        "titre": document.titre,
        "nom_original": document.nom_original,
        "type_mime": document.type_mime,
        "taille": document.taille,
        "date_creation": document.date_creation,
        "cree_par_nom": nom_utilisateur(document.cree_par),
        "retire": document.retire,
        "motif_retrait": document.motif_retrait,
        "date_retrait": document.date_retrait,
        "retire_par_nom": nom_utilisateur(document.retire_par),
    }


class RegistreViewSet(viewsets.ViewSet):
    """A subclass names its register, the period's typed fields, and what it adds."""

    permission_classes = [RegistrePermission]
    registre: Registre
    CHAMPS: tuple[str, ...]
    liees: tuple[str, ...]  # what periode_json() reads
    filtre = FiltreSerializer
    LECTURE: dict[str, str] = {}  # action -> permission, for the actions a register adds
    ECRITURE: dict[str, str] = {}
    REFUS: str
    REFUS_LECTURE: str

    # --- What a register fills in ---

    def champs_json(self, periode: Periode, user) -> dict:
        """The period's own fields."""
        raise NotImplementedError

    def filtrer(self, rows, filtres: dict):
        """The register's own filters."""
        return rows

    # --- Shared ---

    def droit(self, action: str, modele: str) -> str:
        meta = getattr(self.registre, modele)._meta
        return f"{meta.app_label}.{action}_{meta.model_name}"

    def periode_json(self, periode: Periode, user, motifs=None) -> dict:
        """A period from complets()."""
        nom = self.registre.periode.PERSONNE
        return {
            "id": periode.pk,
            nom: periode.personne_id,
            f"{nom}_nom": str(periode.personne),
            "unite": periode.unite_id,
            "unite_nom": periode.unite.nom,
            "date_debut": periode.date_debut,
            "date_fin": periode.date_fin,
            "fin": periode.fin,
            "statut": periode.statut,
            "statut_libelle": StatutPeriode(periode.statut).label,
            "date_annulation": periode.date_annulation,
            "motif_annulation": periode.motif_annulation,
            "annule_par_nom": nom_utilisateur(periode.annule_par),
            "operation": operation_json(periode, motifs),
            **self.champs_json(periode, user),
        }

    def personne_json(self, personne: Personne) -> dict:
        """D10: the person's page."""
        user = self.request.user
        periodes = list(
            self.registre.periodes_de(personne)
            .complets()
            .select_related(*self.liees)
            .prefetch_related("changements__operation", "changements__cree_par__agent")
        )
        changements = [c for periode in periodes for c in periode.changements.all()]
        motifs = derniers_motifs([row.operation_id for row in (*periodes, *changements)])
        libres = (StatutPeriode.BROUILLON, StatutPeriode.REJETE)
        data = {
            "id": personne.pk,
            "nom_complet": str(personne),
            **{name: getattr(personne, name) for name in IDENTITE},
            "agent": None,
            # Whether only the chef or the Direction RH corrects the identity (D5).
            "identite_fixe": any(periode.statut not in libres for periode in periodes),
            self.registre.periodes: [
                {
                    **self.periode_json(periode, user, motifs),
                    "changements": [
                        {
                            "id": c.pk,
                            "date_fin": c.date_fin,
                            "motif": c.motif,
                            "auteur_nom": nom_utilisateur(c.cree_par),
                            "date_creation": c.date_creation,
                            "operation": operation_json(c, motifs),
                        }
                        for c in periode.changements.all()
                    ],
                }
                for periode in periodes
            ],
        }
        if personne.agent_id:
            data["agent"] = {"id": personne.agent_id, "matricule": personne.agent.matricule}
        if user.has_perm(self.droit("view_contact", "personne")):
            data |= {name: getattr(personne, name) for name in CONTACT}
        if user.has_perm(self.droit("view", "document")):
            documents = personne.documents.select_related("cree_par__agent", "retire_par__agent")
            data["documents"] = [document_json(document) for document in documents]
        return data

    def personne(self) -> Personne:
        personnes = self.registre.personne.objects.select_related("agent")
        return get_object_or_404(personnes, pk=self.kwargs["pk"])

    def periode(self) -> Periode:
        lien = f"{self.registre.periode.PERSONNE}_id"
        return get_object_or_404(
            self.registre.periode, pk=self.kwargs["periode_pk"], **{lien: self.kwargs["pk"]}
        )

    def document(self):
        lien = f"{self.registre.document.PERSONNE}_id"
        return get_object_or_404(
            self.registre.document, pk=self.kwargs["document_pk"], **{lien: self.kwargs["pk"]}
        )

    def faire(self, action, *args, code=status.HTTP_200_OK, **kwargs) -> Response:
        """Every write answers with the person's page."""
        try:
            row = action(*args, **kwargs)
        except DjangoValidationError as error:
            raise drf(error) from error
        self.kwargs.setdefault("pk", row.pk if row else None)
        return Response(self.personne_json(self.personne()), status=code)

    def saisie(self, data, periode: Periode | None = None):
        form = formulaire(self.registre.periode, self.CHAMPS)
        return form(periode, data=data, partial=periode is not None)

    def list(self, request):
        params = self.filtre(data=request.query_params)
        params.is_valid(raise_exception=True)
        filtres = params.validated_data
        personne = self.registre.periode.PERSONNE
        rows = mots(
            self.registre.periode.objects.complets().select_related(*self.liees),
            tuple(f"{personne}__{nom}" for nom in ("nom", "postnom", "prenom")),
            filtres.get("q"),
        )
        if filtres.get("unite"):
            rows = rows.filter(unite_id__in=sous_unites(filtres["unite"].pk))
        if filtres.get("statut"):
            rows = rows.filter(statut=filtres["statut"])
        paginator = AbsencePagination()
        page = paginator.paginate_queryset(self.filtrer(rows, filtres), request, view=self)
        motifs = derniers_motifs([row.operation_id for row in page])
        return paginator.get_paginated_response(
            [self.periode_json(row, request.user, motifs) for row in page]
        )

    def create(self, request):
        personne = formulaire(self.registre.personne, (*IDENTITE, *CONTACT))(data=request.data)
        saisie = request.data.get(self.registre.periode._meta.model_name) or {}
        periode = self.saisie(saisie)
        valides = [personne.is_valid(), periode.is_valid()]
        if not all(valides):
            raise serializers.ValidationError({**personne.errors, **periode.errors})
        return self.faire(self.registre.ajouter_personne, personne.validated_data,
                          dict(periode.validated_data), request_author(request),
                          a_soumettre(saisie),
                          code=status.HTTP_201_CREATED)  # fmt: skip

    def retrieve(self, request, pk=None):
        return Response(self.personne_json(self.personne()))

    def partial_update(self, request, pk=None):
        personne = self.personne()
        form = formulaire(self.registre.personne, (*IDENTITE, *CONTACT))
        data = form(personne, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        return self.faire(self.registre.corriger_identite, personne, data.validated_data,
                          request_author(request))  # fmt: skip

    def ajouter(self, request, pk=None):
        personne = self.personne()
        form = self.saisie(request.data)
        form.is_valid(raise_exception=True)
        return self.faire(self.registre.ajouter_periode, personne, dict(form.validated_data),
                          request_author(request), a_soumettre(request.data),
                          code=status.HTTP_201_CREATED)  # fmt: skip

    def corriger(self, request, pk=None, periode_pk=None):
        periode = self.periode()
        form = self.saisie(request.data, periode)
        form.is_valid(raise_exception=True)
        return self.faire(self.registre.corriger_periode, periode, dict(form.validated_data),
                          request_author(request),
                          a_soumettre(request.data))  # fmt: skip

    def changement(self, request, pk=None, periode_pk=None, changement_pk=None):
        periode = self.periode()
        ancien = None
        if changement_pk is not None:
            ancien = get_object_or_404(periode.changements, pk=changement_pk)
        form = ChangementSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return self.faire(self.registre.changer_fin, periode, auteur=request_author(request),
                          changement=ancien, **form.validated_data)  # fmt: skip

    def annulation(self, request, pk=None, periode_pk=None):
        return self.faire(self.registre.annuler, self.periode(),
                          request.data.get("motif_annulation", ""),
                          request_author(request))  # fmt: skip

    def deposer(self, request, pk=None):
        personne = self.personne()
        form = DepotSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return self.faire(self.registre.deposer, personne, auteur=request_author(request),
                          code=status.HTTP_201_CREATED, **form.validated_data)  # fmt: skip

    def fichier(self, request, pk=None, document_pk=None):
        return reponse_fichier(self.document(), request)

    def retrait(self, request, pk=None, document_pk=None):
        motif = request.data.get("motif", "")
        return self.faire(self.document().retirer, motif, request_author(request))

    def doublons(self, request):
        params = DoublonsSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        periodes = self.registre.periodes
        rows = self.registre.doublons(**params.validated_data).prefetch_related(periodes)
        return Response([
            {"id": row.pk, "nom": str(row), "date_naissance": row.date_naissance,
             "lieu_naissance": row.lieu_naissance,
             periodes: len(self.registre.periodes_de(row).all())}
            for row in rows
        ])  # fmt: skip

    def engagement(self, request, pk=None):
        """D17, D19: the phone and email go to whoever may hire."""
        personne = self.personne()
        refus = self.registre.refus_engagement(personne)
        if refus:
            raise serializers.ValidationError(refus)
        return Response({
            "id": personne.pk,
            "nom_complet": str(personne),
            **{name: getattr(personne, name) for name in (*IDENTITE, *CONTACT)},
            "dernier_jour": self.registre.dernier_jour(personne),
        })  # fmt: skip


def routes(viewset: type[RegistreViewSet], propres=()) -> list:
    """The shared URLs, after the register's own: (path, {method: action}, name)."""
    registre = viewset.registre
    app = registre.app
    periode = f"<int:pk>/{registre.periodes}/<int:periode_pk>/"
    document = "<int:pk>/documents/<int:document_pk>/"
    partagees = [
        ("", {"get": "list", "post": "create"}, ""),
        ("doublons/", {"get": "doublons"}, "doublons"),
        ("<int:pk>/", {"get": "retrieve", "patch": "partial_update"}, "detail"),
        ("<int:pk>/engagement/", {"get": "engagement"}, "engagement"),
        (f"<int:pk>/{registre.periodes}/", {"post": "ajouter"}, "periodes"),
        (periode, {"patch": "corriger"}, "periode"),
        (f"{periode}changements/", {"post": "changement"}, "changements"),
        (f"{periode}changements/<int:changement_pk>/", {"patch": "changement"}, "changement"),
        (f"{periode}annulation/", {"post": "annulation"}, "annulation"),
        ("<int:pk>/documents/", {"post": "deposer"}, "documents"),
        (f"{document}fichier/", {"get": "fichier"}, "fichier"),
        (f"{document}retrait/", {"post": "retrait"}, "retrait"),
    ]
    return [
        path(url, viewset.as_view(actions), name=f"{app}-{nom}" if nom else app)
        for url, actions, nom in (*propres, *partagees)
    ]
