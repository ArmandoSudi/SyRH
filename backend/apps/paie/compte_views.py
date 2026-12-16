"""« Comptes bancaires »: where each agent is paid, and the entries that wait for their validation
(bank transfer D1 to D7, D20, specs/2026-12-16-bank-transfer).

GET  /api/paie/comptes/                the agents with a contract, their accounts, the banks
POST /api/paie/comptes/                enter an account, submitted at once
PATCH /api/paie/comptes/<id>/          correct a rejected entry, submitted again
POST /api/paie/comptes/<id>/retirer/   withdraw it

Every write goes through apps.agents.comptes."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response

from apps.agents import comptes
from apps.agents.models import Agent, CompteBancaire, StatutAgent
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import Banque
from apps.validations.models import Decision, StatutOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from .calcul_views import CalculPermission

JAMAIS_PAYES = (StatutAgent.SANS_CONTRAT, StatutAgent.EN_VALIDATION)


class ComptePermission(CalculPermission):
    message = "Vous ne pouvez pas accéder aux comptes bancaires des agents."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and (
            request.method in SAFE_METHODS
            or request.user.has_perm("agents.add_comptebancaire")
        )  # fmt: skip


class CompteSerializer(serializers.ModelSerializer):
    """The values of an entry; the model checks them."""

    agent = serializers.PrimaryKeyRelatedField(
        queryset=Agent.objects.all(),
        error_messages={"required": "Choisissez un agent.", "null": "Choisissez un agent."},
    )
    banque = serializers.PrimaryKeyRelatedField(
        queryset=Banque.objects.all(),
        error_messages={"required": "Choisissez une banque.", "null": "Choisissez une banque."},
    )

    class Meta:
        model = CompteBancaire
        fields = ["agent", "banque", "numero", "date_effet"]
        validators = []


def compte_json(compte: CompteBancaire | None) -> dict | None:
    if compte is None:
        return None
    return {"id": compte.pk, "banque": compte.banque_id, **comptes.decrire(compte)}


def saisie_json(compte: CompteBancaire | None) -> dict | None:
    """The open entry, with its author and why it was rejected."""
    if compte is None:
        return None
    operation = compte.operation
    rejets = [d for d in operation.decisions.all() if d.resultat == Decision.Resultat.REJETEE]
    return {
        **compte_json(compte),
        "statut": operation.statut,
        "statut_libelle": operation.get_statut_display(),
        "auteur": nom_utilisateur(operation.auteur),
        "motif": rejets[-1].motif
        if rejets and operation.statut == StatutOperation.REJETEE
        else None,
    }


class CompteViewSet(viewsets.GenericViewSet):
    MODULE = "paie"
    permission_classes = [ComptePermission]
    serializer_class = CompteSerializer
    queryset = CompteBancaire.objects.all()

    def ecrire(self, faire):
        try:
            return faire()
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error

    def list(self, request):
        jour = timezone.localdate()
        rangs = (
            CompteBancaire.objects.filter(retire=False)
            .select_related("banque", "operation__auteur__agent")
            .prefetch_related("operation__decisions")
            .order_by("date_effet")
        )
        agents = (
            Agent.objects.with_statut(jour)
            .exclude(statut__in=JAMAIS_PAYES)
            .prefetch_related(
                Prefetch("comptes_bancaires", queryset=rangs),
                "affectations__unite", "affectations__operation",
            )
            .order_by("nom", "postnom", "prenom", "pk")
        )  # fmt: skip
        return Response({
            "agents": [self.ligne(agent, jour) for agent in agents],
            "banques": [
                {"id": b.pk, "code": b.code, "nom": b.nom} for b in Banque.objects.ouvertes(jour)
            ],
        })  # fmt: skip

    @staticmethod
    def ligne(agent: Agent, jour) -> dict:
        valides = agent.validees("comptes_bancaires")
        ouvertes = [c for c in agent.comptes_bancaires.all() if c not in valides]
        affectation = agent.affectation_au(jour)
        return {
            "agent": agent.pk,
            "matricule": agent.matricule,
            "agent_nom": nom_agent(agent),
            "unite_nom": affectation.unite.nom if affectation else "",
            "sorti": agent.statut == StatutAgent.SORTI,
            "compte": compte_json(agent.compte_bancaire_au(jour)),
            "a_venir": compte_json(next((c for c in valides if c.date_effet > jour), None)),
            "saisie": saisie_json(ouvertes[0] if ouvertes else None),
        }

    def reponse(self, compte: CompteBancaire, code=status.HTTP_200_OK) -> Response:
        return Response({"id": compte.pk, "statut": compte.operation.statut}, status=code)

    def create(self, request):
        donnees = self.get_serializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        valeurs = dict(donnees.validated_data)
        agent = valeurs.pop("agent")
        compte = self.ecrire(lambda: comptes.saisir(agent, valeurs, request_author(request)))
        return self.reponse(compte, status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        compte = get_object_or_404(CompteBancaire, pk=pk)
        donnees = self.get_serializer(compte, data=request.data, partial=True)
        donnees.is_valid(raise_exception=True)
        valeurs = {c: v for c, v in donnees.validated_data.items() if c in comptes.CHAMPS}
        return self.reponse(
            self.ecrire(lambda: comptes.corriger(compte, valeurs, request_author(request)))
        )

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        compte = get_object_or_404(CompteBancaire, pk=pk)
        self.ecrire(lambda: comptes.retirer(compte, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
