"""The « Saisie du mois » grid: a month's absences for many agents at once (days of absence for
pay D14 to D18, ADM-01).

GET  /api/agents/absences/saisie/?mois=YYYY-MM&unite=
                                  the agents in service in a unit and those below it, with
                                  their absences of the month, the holidays and the types
POST /api/agents/absences/saisie/ {mois, type, lignes: [{agent, jours: [YYYY-MM-DD]}]}
                                  one absence per run of clicked days, saved and submitted
                                  together, or nothing: {agents: [{agent, nom, erreurs}]}

Both need add_absence. Every absence goes through absences.enregistrer(), so the rules are
those of the fiche.
"""

from datetime import date, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import (
    JourFerie,
    NatureAbsence,
    TypeAbsence,
    UniteOrganisationnelle,
    fr,
)
from apps.validations import services
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_agent

from . import absences
from .absence_views import REFUS
from .conge_views import PlanningSerializer
from .jours_paie import fin_du_mois, unites_au
from .models import VALIDEE, Absence, Agent, Contrat, ReleveAbsences
from .recherche import sous_unites

TYPE_HORS_GRILLE = (
    "Ce type s'enregistre sur la fiche de l'agent : il exige une pièce ou a ses propres règles."
)
JOUR_HORS_MOIS = "Le {jour} n'est pas dans le mois choisi."
JOUR_NON_COMPTE = "Le {jour} est un dimanche ou un jour férié."
AGENT_EN_DOUBLE = "Un agent figure deux fois."
AGENTS_MAX = 600


def types_de_la_grille():
    """D15: ordinary types with no piece, not taken from annual leave."""
    return TypeAbsence.objects.filter(
        nature=NatureAbsence.ORDINAIRE, type_document__isnull=True, compte_conge=False
    )


def periodes(jours: list[date], feries: set[date]) -> list[tuple[date, date]]:
    """D16: the clicked days as runs; a Sunday or a holiday between two days joins them."""
    runs: list[tuple[date, date]] = []
    for jour in sorted(set(jours)):
        if runs:
            debut, fin = runs[-1]
            entre = (fin + timedelta(days=n) for n in range(1, (jour - fin).days))
            if all(j.weekday() == 6 or j in feries for j in entre):
                runs[-1] = (debut, jour)
                continue
        runs.append((jour, jour))
    return runs


def grille(debut: date, unite: UniteOrganisationnelle) -> dict:
    fin = fin_du_mois(debut)
    contrats = Contrat.objects.filter(VALIDEE, agent=OuterRef("pk"), date_debut__lte=fin)
    contrats = contrats.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=debut))
    du_mois = (
        Absence.objects.filter(date_debut__lte=fin)
        .comptees()
        .with_statut()
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .select_related("type")
        .order_by("date_debut")
    )
    agents = list(
        Agent.objects.filter(Exists(contrats))
        .exclude(pk__in=Agent.objects.sortis(debut).values("pk"))
        .prefetch_related(Prefetch("absences", queryset=du_mois, to_attr="absences_du_mois"))
        .order_by("nom", "postnom", "prenom", "pk")
    )
    unites, postes = sous_unites(unite.pk), unites_au((a.pk for a in agents), fin)
    feries = JourFerie.objects.noms(debut, fin)
    return {
        "mois": debut.strftime("%Y-%m"),
        "jours_feries": [{"date": d, "nom": feries[d]} for d in sorted(feries)],
        "types": [{"id": t.pk, "nom": t.nom, "effet_paie_libelle": t.get_effet_paie_display(),
                   "avec_validation": t.avec_validation}
                  for t in types_de_la_grille().filter(date_ouverture__lte=fin)
                  .exclude(date_fermeture__lte=debut)],
        # D18: what is added now comes as a correction.
        "releve_soumis": ReleveAbsences.objects.filter(mois=debut)
        .exclude(operation__statut=StatutOperation.REJETEE).exists(),
        "agents": [{
            "id": a.pk,
            "matricule": a.matricule,
            "nom": nom_agent(a),
            "absences": [{
                "id": r.pk,
                "type_nom": r.type.nom,
                "date_debut": r.date_debut,
                "fin_effective": r.fin_absence,
                "statut": r.statut,
            } for r in a.absences_du_mois],
        } for a in agents if postes.get(a.pk) in unites],
    }  # fmt: skip


class SaisieGetSerializer(PlanningSerializer):
    unite = serializers.PrimaryKeyRelatedField(queryset=UniteOrganisationnelle.objects.all())


class LigneSerializer(serializers.Serializer):
    agent = serializers.PrimaryKeyRelatedField(queryset=Agent.objects.all())
    jours = serializers.ListField(child=serializers.DateField(), allow_empty=False, max_length=31)


class SaisiePostSerializer(PlanningSerializer):
    mois = serializers.CharField()
    unite = None
    type = serializers.PrimaryKeyRelatedField(queryset=TypeAbsence.objects.all())
    lignes = LigneSerializer(many=True, allow_empty=False, max_length=AGENTS_MAX)

    def validate_type(self, value: TypeAbsence) -> TypeAbsence:
        if not types_de_la_grille().filter(pk=value.pk).exists():
            raise serializers.ValidationError(TYPE_HORS_GRILLE)
        return value

    def validate_lignes(self, value: list[dict]) -> list[dict]:
        if len({ligne["agent"].pk for ligne in value}) != len(value):
            raise serializers.ValidationError(AGENT_EN_DOUBLE)
        return value


class LignesRefusees(Exception):
    """Some rows are refused: nothing is saved (D17)."""

    def __init__(self, agents: list[dict]):
        super().__init__("lignes refusées")
        self.agents = agents


def _enregistrer_ligne(agent, type_, jours, mois, feries, auteur) -> list[Absence]:
    for jour in jours:
        if not mois <= jour <= fin_du_mois(mois):
            raise DjangoValidationError(JOUR_HORS_MOIS.format(jour=fr(jour)))
        if jour.weekday() == 6 or jour in feries:
            raise DjangoValidationError(JOUR_NON_COMPTE.format(jour=fr(jour)))
    return [
        absences.enregistrer(agent, {"type": type_, "date_debut": du, "date_fin": au}, [], auteur)
        for du, au in periodes(jours, feries)
    ]


@transaction.atomic
def enregistrer(mois: date, type_: TypeAbsence, lignes: list[dict], auteur) -> list[Absence]:
    """D16, D17: every row saved, then submitted in the author's name; or none."""
    feries = JourFerie.objects.dates(mois, fin_du_mois(mois))
    rows, refus = [], []
    for ligne in lignes:
        agent = ligne["agent"]
        try:
            with transaction.atomic():
                rows += _enregistrer_ligne(agent, type_, ligne["jours"], mois, feries, auteur)
        except DjangoValidationError as error:
            refus.append({"agent": agent.pk, "nom": nom_agent(agent),
                          "erreurs": list(dict.fromkeys(error.messages))})  # fmt: skip
    if refus:
        raise LignesRefusees(refus)
    for row in rows:
        if row.operation is not None:
            services.soumettre(row.operation, auteur)
    return rows


class SaisiePermission(BasePermission):
    """D21: the right to record absences."""

    message = REFUS

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.has_perm(module_permission("agents"))
            and user.has_perm("agents.add_absence")
        )


class SaisieMoisView(APIView):
    permission_classes = [SaisiePermission]

    def get(self, request):
        data = SaisieGetSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        debut = data.validated_data.get("mois") or timezone.localdate().replace(day=1)
        return Response(grille(debut, data.validated_data["unite"]))

    def post(self, request):
        data = SaisiePostSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        try:
            rows = enregistrer(v["mois"], v["type"], v["lignes"], request_author(request))
        except LignesRefusees as error:
            return Response({"agents": error.agents}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return Response({"absences": len(rows)}, status=status.HTTP_201_CREATED)
