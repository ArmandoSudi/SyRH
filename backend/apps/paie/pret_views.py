"""« Prêts et avances »: the loans, what each has left, and the entries that wait for their
validation (advances and loans D13 to D15, D19, specs/2026-12-16-advances-and-loans).

GET   /api/paie/prets/                              the loans, the agents, the next pay
POST  /api/paie/prets/                              enter a loan, submitted at once
GET   /api/paie/prets/<id>/                         with its instalments, month by month
PATCH /api/paie/prets/<id>/                         correct a rejected entry, submitted again
POST  /api/paie/prets/<id>/retirer/                 withdraw it
POST  /api/paie/prets/<id>/changements/             suspend, repay early or stop a loan
PATCH /api/paie/prets/changements/<id>/             correct a rejected change
POST  /api/paie/prets/changements/<id>/retirer/     withdraw it

Every write goes through apps.paie.prets."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.agents.models import Agent, StatutAgent
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.validations.models import EN_COURS, Decision, StatutOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import prets
from .models import STATUTS_RETENUS, ChangementPret, LigneBulletin, Pret

JAMAIS_PAYES = (StatutAgent.SANS_CONTRAT, StatutAgent.EN_VALIDATION)
# The states of a loan, in the order of the page's filter.
ETATS = {
    "attente": "En validation",
    "rejete": "Rejeté",
    "a_venir": "À venir",
    "en_cours": "En cours",
    "suspendu": "Suspendu",
    "solde": "Remboursé",
    "arrete": "Arrêté",
}


class PretPermission(BasePermission):
    message = "Vous ne pouvez pas accéder aux prêts et avances des agents."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.has_perm(module_permission("paie"))
            and user.has_perm("paie.view_pret")
            and (request.method in SAFE_METHODS or user.has_perm("paie.saisir_prets"))
        )


class MoisField(serializers.DateField):
    """« 2026-12 », its first day."""

    def __init__(self, **kwargs):
        super().__init__(input_formats=["%Y-%m"], required=False, allow_null=True, **kwargs)
        self.error_messages["invalid"] = "Choisissez un mois."


class NombreMoisField(serializers.IntegerField):
    def __init__(self, **kwargs):
        super().__init__(required=False, allow_null=True, **kwargs)
        self.error_messages["invalid"] = "Indiquez un nombre de mois entier."


class PretSerializer(serializers.Serializer):
    """The shape of an entry; apps.paie.prets checks the values."""

    nature = serializers.CharField(required=False, allow_blank=True)
    montant = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    premier_mois = MoisField()
    nombre_mois = NombreMoisField()
    motif = serializers.CharField(required=False, allow_blank=True)


class ChangementSerializer(serializers.Serializer):
    genre = serializers.CharField(required=False, allow_blank=True)
    premier_mois = MoisField()
    nombre_mois = NombreMoisField()
    montant = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    recu_le = serializers.DateField(required=False, allow_null=True)
    motif = serializers.CharField(required=False, allow_blank=True)


class AgentSerializer(serializers.Serializer):
    agent = serializers.PrimaryKeyRelatedField(
        queryset=Agent.objects.all(),
        error_messages={"required": "Choisissez un agent.", "null": "Choisissez un agent."},
    )


def operation_json(operation) -> dict:
    rejets = [d for d in operation.decisions.all() if d.resultat == Decision.Resultat.REJETEE]
    rejetee = operation.statut == StatutOperation.REJETEE
    return {
        "statut": operation.statut,
        "statut_libelle": operation.get_statut_display(),
        "auteur": nom_utilisateur(operation.auteur),
        "motif_rejet": rejets[-1].motif if rejets and rejetee else None,
    }


def mois_json(donnees: dict) -> dict:
    mois = donnees["premier_mois"]
    return {**donnees, "premier_mois": f"{mois:%Y-%m}" if mois else None}


def changement_json(changement: ChangementPret) -> dict:
    return {
        "id": changement.pk,
        **mois_json(prets.decrire_changement(changement)),
        **operation_json(changement.operation),
    }


def etat(compte: prets.Compte, prochain) -> str:
    statut = compte.pret.operation.statut
    if statut != StatutOperation.VALIDEE:
        return "attente" if statut in EN_COURS else "rejete"
    if compte.arrete:
        return "arrete"
    if not compte.reste:
        return "solde"
    if compte.pret.premier_mois > prochain:
        return "a_venir"
    return "suspendu" if prochain in compte.suspendus else "en_cours"


def pret_json(compte: prets.Compte, agent: Agent, prochain) -> dict:
    pret, code = compte.pret, etat(compte, prochain)
    fin = compte.fin_prevue(prochain)
    changements = [changement_json(c) for c in pret.changements.all()]
    return {
        "id": pret.pk,
        "agent": pret.agent_id,
        "matricule": agent.matricule,
        "agent_nom": nom_agent(agent),
        "hors_service": agent.statut != StatutAgent.ACTIF,
        "agent_statut": StatutAgent(agent.statut).label,
        **mois_json(prets.decrire(pret)),
        **operation_json(pret.operation),
        "etat": code,
        "etat_libelle": ETATS[code],
        "retenu": f"{compte.retenu:.2f}",
        "rembourse": f"{compte.rembourse:.2f}",
        "reste": f"{compte.reste:.2f}",
        "abandonne": f"{compte.solde:.2f}" if compte.arrete else None,
        "fin_prevue": f"{fin:%Y-%m}" if fin else None,
        "changements": changements,
    }


def faire_ou_refuser(faire):
    try:
        return faire()
    except DjangoValidationError as error:
        raise serializers.ValidationError(as_drf_errors(error)) from error


class PretView(APIView):
    permission_classes = [PretPermission]

    def lire(self, modele, request) -> dict:
        donnees = modele(data=request.data)
        donnees.is_valid(raise_exception=True)
        return dict(donnees.validated_data)

    def reponse(self, saisie, code=status.HTTP_200_OK) -> Response:
        return Response({"id": saisie.pk, "statut": saisie.operation.statut}, status=code)


class PretsView(PretView):
    def get(self, request):
        prochain = prets.prochain_mois()
        agents = {
            a.pk: a
            for a in Agent.objects.with_statut(timezone.localdate())
            .exclude(statut__in=JAMAIS_PAYES)
            .order_by("nom", "postnom", "prenom", "pk")
        }
        rangees = list(
            Pret.objects.filter(retire=False, agent__in=agents)
            .select_related("operation__auteur__agent")
            .prefetch_related("operation__decisions", prets.changements_prefetch())
        )
        nets = prets.derniers_nets(agents)
        rang = {pk: n for n, pk in enumerate(agents)}
        comptes = sorted(
            prets.comptes(rangees).values(),
            key=lambda c: (rang[c.pret.agent_id], -c.pret.premier_mois.toordinal(), -c.pret.pk),
        )
        return Response({
            "prochain_mois": f"{prochain:%Y-%m}",
            "etats": [{"code": c, "libelle": lib} for c, lib in ETATS.items()],
            "prets": [pret_json(c, agents[c.pret.agent_id], prochain) for c in comptes],
            "agents": [
                {
                    "id": a.pk, "matricule": a.matricule, "nom": nom_agent(a),
                    "dernier_net": nets.get(a.pk),
                }
                for a in agents.values()
                if a.statut != StatutAgent.SORTI
            ],
        })  # fmt: skip

    def post(self, request):
        agent = self.lire(AgentSerializer, request)["agent"]
        donnees = self.lire(PretSerializer, request)
        pret = faire_ou_refuser(lambda: prets.saisir(agent, donnees, request_author(request)))
        return self.reponse(pret, status.HTTP_201_CREATED)


class UnPretView(PretView):
    def get(self, request, pk):
        """The instalments, the oldest first; the changes are in the list."""
        pret = get_object_or_404(Pret, pk=pk)
        lignes = LigneBulletin.objects.filter(
            pret=pret,
            bulletin__cloture__remplace=False,
            bulletin__cloture__operation__statut__in=STATUTS_RETENUS,
        ).order_by("bulletin__cloture__periode__mois")
        return Response({
            "retenues": [
                {
                    "mois": f"{mois:%Y-%m}", "montant": f"{montant:.2f}", "reste": f"{reste:.2f}",
                    "provisoire": statut != StatutOperation.VALIDEE,
                }
                for mois, montant, reste, statut in lignes.values_list(
                    "bulletin__cloture__periode__mois", "montant", "reste",
                    "bulletin__cloture__operation__statut",
                )
            ]
        })  # fmt: skip

    def patch(self, request, pk):
        pret, donnees = get_object_or_404(Pret, pk=pk), self.lire(PretSerializer, request)
        auteur = request_author(request)
        return self.reponse(faire_ou_refuser(lambda: prets.corriger(pret, donnees, auteur)))


class ChangerView(PretView):
    def post(self, request, pk):
        pret, donnees = get_object_or_404(Pret, pk=pk), self.lire(ChangementSerializer, request)
        auteur = request_author(request)
        changement = faire_ou_refuser(lambda: prets.changer(pret, donnees, auteur))
        return self.reponse(changement, status.HTTP_201_CREATED)


class UnChangementView(PretView):
    def patch(self, request, pk):
        changement = get_object_or_404(ChangementPret, pk=pk)
        donnees, auteur = self.lire(ChangementSerializer, request), request_author(request)
        return self.reponse(faire_ou_refuser(lambda: prets.corriger(changement, donnees, auteur)))


class RetirerView(PretView):
    modele = None

    def post(self, request, pk):
        saisie = get_object_or_404(self.modele, pk=pk)
        faire_ou_refuser(lambda: prets.retirer(saisie, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
