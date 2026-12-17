"""« Décomptes finals »: the agents who left, their final settlement and its estimate (final
settlement D16, D17, D20, specs/2026-12-17-final-settlement).

GET   /api/paie/decomptes/                  the exits and the décomptes, with their state
POST  /api/paie/decomptes/                  enter a décompte, submitted at once
POST  /api/paie/decomptes/estimation/       the days proposed and the pay of the month, not saved
GET   /api/paie/decomptes/<id>/             with the pay of the month, paid or estimated
PATCH /api/paie/decomptes/<id>/             correct a rejected one, submitted again
POST  /api/paie/decomptes/<id>/retirer/     withdraw it
POST  /api/paie/decomptes/<id>/annuler/     give up a validated one, not paid

Every write goes through apps.paie.decomptes."""

from decimal import Decimal

from django.db.models import F
from django.db.models.fields.json import KT
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.agents.ayants_droit import ayants_droit
from apps.agents.models import VALIDEE, Sortie
from apps.core.mixins import request_author
from apps.validations.models import EN_COURS, StatutOperation
from apps.validations.serializers import nom_agent

from . import decomptes, prets
from .models import DecompteFinal, PeriodePaie, Pret
from .pret_views import AgentSerializer, faire_ou_refuser, operation_json
from .reponses import reponse_agent, simple

# The states, in the order of the page's filter.
ETATS = {
    "a_preparer": "À préparer",
    "attente": "En validation",
    "rejete": "Rejeté",
    "a_payer": "À payer",
    "paye": "Payé",
    "annule": "Annulé",
    "ancienne": "Avant la première paie",
}
# What the page shows of a pay, from the detail of the payslip.
PAIE = (
    "jours_service", "jours_dus", "total_brut", "logement", "transport", "autres_avantages",
    "retenue", "retenues", "retenue_decision", "elements", "rappels", "trop_percu", "rattrapages",
    "prets", "decompte", "total_retenues", "net", "problemes",
)  # fmt: skip


class DecomptePermission(BasePermission):
    message = "Vous ne pouvez pas accéder aux décomptes finals des agents."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.has_perm(module_permission("paie"))
            and user.has_perm("paie.view_decomptefinal")
            and (request.method in SAFE_METHODS or user.has_perm("paie.saisir_decomptes"))
        )


class LigneSerializer(serializers.Serializer):
    rubrique = serializers.IntegerField(required=False, allow_null=True)
    montant = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    motif = serializers.CharField(required=False, allow_blank=True)


class DecompteSerializer(serializers.Serializer):
    """The shape of an entry; apps.paie.decomptes checks the values."""

    jours_conge = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    motif_conge = serializers.CharField(required=False, allow_blank=True)
    lignes = LigneSerializer(many=True, required=False, max_length=30)


def sortie_json(sortie: Sortie) -> dict:
    return {
        "date": sortie.date_sortie,
        "motif": sortie.motif.nom,
        "deces": sortie.motif.deces,
    }


def paie_json(mois, detail: dict, *, payee: bool) -> dict:
    """The pay of the month, paid or estimated."""
    return {
        "mois": f"{mois:%Y-%m}",
        "payee": payee,
        **{champ: detail.get(champ) for champ in PAIE},
    }


def estimation_json(mois, paie) -> dict | None:
    return None if paie is None else paie_json(mois, simple(reponse_agent("", paie)), payee=False)


def prets_restants(agents) -> dict:
    """By agent, what is left of their validated loans."""
    valides = Pret.objects.filter(agent__in=agents, operation__statut=StatutOperation.VALIDEE)
    restes: dict[int, Decimal] = {}
    for compte in prets.comptes(valides).values():
        agent = compte.pret.agent_id
        restes[agent] = restes.get(agent, prets.ZERO) + compte.reste
    return restes


def etat(decompte: DecompteFinal, reglement: dict | None) -> str:
    statut = decompte.operation.statut
    if decompte.retire:
        return "annule"
    if statut != StatutOperation.VALIDEE:
        return "attente" if statut in EN_COURS else "rejete"
    return "paye" if reglement else "a_payer"


class DecompteView(APIView):
    permission_classes = [DecomptePermission]

    def lire(self, modele, request) -> dict:
        donnees = modele(data=request.data)
        donnees.is_valid(raise_exception=True)
        return dict(donnees.validated_data)

    def reponse(self, decompte, code=status.HTTP_200_OK) -> Response:
        return Response({"id": decompte.pk, "statut": decompte.operation.statut}, status=code)


class DecomptesView(DecompteView):
    def get(self, request):
        sorties = list(
            Sortie.objects.filter(VALIDEE).select_related("motif", "agent")
            .order_by("-date_sortie", "agent__nom", "agent__postnom", "agent__prenom", "agent_id")
        )  # fmt: skip
        agents = [s.agent_id for s in sorties]
        par_agent: dict[int, list[DecompteFinal]] = {}
        # One withdrawn after a rejection was never agreed: it is not shown.
        rangees = (
            DecompteFinal.objects.filter(agent__in=agents)
            .exclude(retire=True, motif_annulation="")
            .select_related("operation__auteur__agent")
            .prefetch_related("operation__decisions", "lignes__rubrique")
        )
        for decompte in rangees:
            par_agent.setdefault(decompte.agent_id, []).append(decompte)
        reglements = {
            b["decompte"]: b
            for b in decomptes.payes()
            .order_by()
            .values(
                "decompte",
                "net",
                mois=F("cloture__periode__mois"),
                statut=F("cloture__operation__statut"),
                reste_du=KT("detail__decompte__reste_du"),
            )  # fmt: skip
        }
        restes = prets_restants(agents)
        premier = PeriodePaie.objects.order_by("mois").values_list("mois", flat=True).first()
        prochain = prets.prochain_mois()
        lignes = []
        for sortie in sorties:
            agent = sortie.agent
            commun = {
                "agent": agent.pk, "matricule": agent.matricule, "agent_nom": nom_agent(agent),
                "sortie": sortie_json(sortie),
                "prets_reste": f"{restes.get(agent.pk, prets.ZERO):.2f}",
            }  # fmt: skip
            siens = par_agent.get(agent.pk, [])
            if all(d.retire for d in siens):
                ancienne = premier is not None and sortie.date_sortie < premier
                code = "ancienne" if ancienne else "a_preparer"
                lignes.append(
                    {**commun, "id": None, "etat": code, "etat_libelle": ETATS[code],
                     "decompte": None, "mois": None, "net": None, "reste_du": None,
                     "provisoire": False}
                )  # fmt: skip
            for decompte in siens:
                regle = reglements.get(decompte.pk)
                code = etat(decompte, regle)
                mois = None
                if regle:
                    mois = regle["mois"]
                elif code == "a_payer":
                    mois = max(sortie.date_sortie.replace(day=1), prochain)
                lignes.append({
                    **commun,
                    "id": decompte.pk,
                    "etat": code,
                    "etat_libelle": ETATS[code],
                    "decompte": {
                        **decomptes.decrire(decompte),
                        **operation_json(decompte.operation),
                        "motif_annulation": decompte.motif_annulation,
                    },
                    "mois": f"{mois:%Y-%m}" if mois else None,
                    "net": f"{regle['net']:.2f}" if regle else None,
                    "reste_du": regle["reste_du"] if regle else None,
                    "provisoire": bool(regle) and regle["statut"] != StatutOperation.VALIDEE,
                })  # fmt: skip
        return Response({
            "prochain_mois": f"{prochain:%Y-%m}",
            "etats": [{"code": c, "libelle": lib} for c, lib in ETATS.items()],
            "rubriques": [
                {"id": r.pk, "code": r.code, "libelle": r.libelle, "nature": r.nature}
                for r in decomptes.rubriques_saisies(prochain)
            ],
            "lignes": lignes,
        })  # fmt: skip

    def post(self, request):
        agent = self.lire(AgentSerializer, request)["agent"]
        donnees = self.lire(DecompteSerializer, request)
        auteur = request_author(request)
        decompte = faire_ou_refuser(lambda: decomptes.saisir(agent, donnees, auteur))
        return self.reponse(decompte, status.HTTP_201_CREATED)


class EstimationView(DecompteView):
    """A POST for its figures only: they are not for a URL."""

    def post(self, request):
        agent = self.lire(AgentSerializer, request)["agent"]
        donnees = self.lire(DecompteSerializer, request)
        propose, mois, paie = faire_ou_refuser(lambda: decomptes.brouillon(agent, donnees))
        return Response({
            "proposition": {
                "solde": None if propose.solde is None else float(propose.solde),
                "deja_payes": float(propose.deja_payes),
                "jours": float(propose.jours),
            },
            "paie": estimation_json(mois, paie),
        })  # fmt: skip


class UnDecompteView(DecompteView):
    def get(self, request, pk):
        decompte = get_object_or_404(
            DecompteFinal.objects.select_related("agent", "operation"), pk=pk
        )
        sortie = get_object_or_404(Sortie.objects.select_related("motif"), agent=decompte.agent)
        bulletin = (
            decomptes.payes().filter(decompte=decompte).select_related("cloture__periode").first()
        )
        paie = None
        if bulletin is not None:
            paie = paie_json(bulletin.cloture.periode.mois, bulletin.detail, payee=True)
        elif not decompte.retire:
            lignes = list(decompte.lignes.select_related("rubrique"))
            paie = estimation_json(*decomptes.estimer(decompte, sortie, lignes))
        return Response({"paie": paie, "ayants_droit": ayants_droit(sortie)})

    def patch(self, request, pk):
        decompte = get_object_or_404(DecompteFinal, pk=pk)
        donnees, auteur = self.lire(DecompteSerializer, request), request_author(request)
        return self.reponse(faire_ou_refuser(lambda: decomptes.corriger(decompte, donnees, auteur)))


class RetirerDecompteView(DecompteView):
    def post(self, request, pk):
        decompte = get_object_or_404(DecompteFinal, pk=pk)
        faire_ou_refuser(lambda: decomptes.retirer(decompte, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AnnulerView(DecompteView):
    def post(self, request, pk):
        decompte = get_object_or_404(DecompteFinal, pk=pk)
        motif = str(request.data.get("motif") or "")
        faire_ou_refuser(lambda: decomptes.annuler(decompte, motif, request_author(request)))
        return Response(status=status.HTTP_204_NO_CONTENT)
