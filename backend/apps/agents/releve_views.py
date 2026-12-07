"""The month's statement for pay: absences (days of absence for pay D7 to D13, D19 to D22) and
overtime (overtime D15 to D18).

GET  /api/agents/absences/paie/?mois=YYYY-MM[&unite=]
                                        the days per agent and effect: those of the statement
                                        once submitted, computed live otherwise; the
                                        corrections, the absences not validated yet and the
                                        statement's state
POST /api/agents/absences/paie/soumettre/
                                        {mois}: submit the month, for the whole ARPTC

Reading needs view_absences_paie, submitting soumettre_releve_absences. The statement is then
validated or rejected through /api/validations/. No reason, birth date
or piece here (D22), nor the work done in overtime.
"""

from collections.abc import Iterable
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors
from apps.referentiels.models import (
    Cle,
    EffetPaie,
    Parametre,
    ParametreManquant,
    TrancheHeures,
    UniteOrganisationnelle,
)
from apps.validations.models import Decision, StatutOperation
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import heures_sup, releves
from .absence_views import AbsencePermission
from .conge_views import PlanningSerializer
from .jours_paie import EFFETS, fin_du_mois, unites_au
from .models import Absence, Agent, ReleveAbsences
from .recherche import sous_unites

REFUS_PAIE = "Vous ne pouvez pas consulter le relevé pour la paie."
REFUS_SOUMETTRE = "Vous ne pouvez pas soumettre le relevé du mois."
S = StatutOperation


class AbsencesPaiePermission(AbsencePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("agents"))):
            self.message = REFUS_PAIE
            return False
        if not user.has_perm("agents.view_absences_paie"):
            self.message = REFUS_PAIE
            return False
        self.message = REFUS_SOUMETTRE
        return request.method == "GET" or user.has_perm("agents.soumettre_releve_absences")


def grouper(lignes: Iterable, unites: set[int] | None, vide, ajouter) -> list[dict]:
    """One row per agent and month, sorted by name: `vide()` gives a new row's figures,
    `ajouter(row, line)` adds a line to them."""
    lignes = [li for li in lignes if unites is None or li.unite_id in unites]
    agents = Agent.objects.in_bulk({li.agent_id for li in lignes})
    noms = dict(
        UniteOrganisationnelle.objects.filter(pk__in={li.unite_id for li in lignes}).values_list(
            "pk", "nom"
        )
    )
    rangees: dict[tuple[date, int], dict] = {}
    for li in lignes:
        agent = agents[li.agent_id]
        rangee = rangees.setdefault((li.mois, li.agent_id), {
            "agent": agent.pk,
            "matricule": agent.matricule,
            "agent_nom": nom_agent(agent),
            "unite_nom": noms.get(li.unite_id),
            "mois": li.mois.strftime("%Y-%m"),
            **vide(),
        })  # fmt: skip
        ajouter(rangee, li)
    return sorted(rangees.values(), key=lambda r: (r["mois"], r["agent_nom"], r["agent"]))


def grouper_absences(lignes: Iterable, unites: set[int] | None) -> list[dict]:
    """The days of each effect."""

    def ajouter(rangee, li):
        rangee["jours"][li.effet_paie] += li.jours
        rangee["calendaires"] += li.calendaires
        libelle = EffetPaie(li.effet_paie).label
        rangee["absences"] += [{**a, "effet_paie_libelle": libelle} for a in li.absences]
        rangee["absences"].sort(key=lambda a: a["du"])

    return grouper(
        lignes,
        unites,
        lambda: {"jours": dict.fromkeys(EFFETS, 0), "calendaires": 0, "absences": []},
        ajouter,
    )


def grouper_heures(lignes: Iterable, unites: set[int] | None) -> list[dict]:
    """The minutes of each overtime band (overtime D15)."""

    def ajouter(rangee, li):
        rangee["tranches"][li.tranche] += li.minutes
        rangee["minutes"] += li.minutes

    return grouper(
        lignes,
        unites,
        lambda: {"tranches": dict.fromkeys(TrancheHeures.values, 0), "minutes": 0},
        ajouter,
    )


def heures_en_attente(debut: date, unites: set[int] | None) -> list[dict]:
    """Overtime D17: the entries with time in the month that are not validated yet."""
    rows = [
        row
        for row in heures_sup.rows_du_mois(debut)
        .filter(operation__statut__in=(S.BROUILLON, S.SOUMISE, S.A_APPROUVER))
        .select_related("agent", "operation")
        .order_by("agent__nom", "agent__postnom", "agent__prenom", "date", "heure_debut")
        if heures_sup.minutes_dans_mois(row, debut)
    ]
    if unites is not None:
        postes = unites_au((r.agent_id for r in rows), fin_du_mois(debut))
        rows = [r for r in rows if postes.get(r.agent_id) in unites]
    return [{
        "id": r.pk,
        "agent": r.agent_id,
        "agent_nom": nom_agent(r.agent),
        "date": r.date,
        "minutes": heures_sup.minutes_dans_mois(r, debut),
        "statut": r.statut,
        "statut_libelle": S(r.statut).label,
    } for r in rows]  # fmt: skip


def en_attente(debut: date, unites: set[int] | None) -> list[dict]:
    """D13: the absences of the month that would change pay once validated."""
    fin = fin_du_mois(debut)
    rows = list(
        Absence.objects.filter(type__effet_paie__in=EFFETS, date_debut__lte=fin)
        .with_statut()
        .filter(statut__in=(S.BROUILLON, S.SOUMISE, S.A_APPROUVER))
        .with_fin_effective()
        .filter(fin_absence__gte=debut)
        .select_related("agent", "type")
        .order_by("agent__nom", "agent__postnom", "agent__prenom", "date_debut")
    )
    if unites is not None:
        postes = unites_au((r.agent_id for r in rows), fin)
        rows = [r for r in rows if postes.get(r.agent_id) in unites]
    return [{
        "id": r.pk,
        "agent": r.agent_id,
        "agent_nom": nom_agent(r.agent),
        "type_nom": r.type.nom,
        "date_debut": r.date_debut,
        "fin_effective": r.fin_absence,
        "statut": r.statut,
        "statut_libelle": S(r.statut).label,
    } for r in rows]  # fmt: skip


def releve_json(releve: ReleveAbsences | None) -> dict | None:
    if releve is None:
        return None
    operation = releve.operation
    rejet = None
    if operation.statut == S.REJETEE:
        rejet = operation.decisions.filter(resultat=Decision.Resultat.REJETEE).last()
    return {
        "id": releve.pk,
        "operation": operation.pk,
        "statut": operation.statut,
        "statut_libelle": operation.get_statut_display(),
        "auteur": nom_utilisateur(operation.auteur),
        "date_soumission": operation.date_soumission,
        "motif_rejet": rejet.motif if rejet else None,
    }


def absences_paie(debut: date, unite: UniteOrganisationnelle | None, user) -> dict:
    """D19: the frozen lines of a submitted or validated month, else today's count."""
    unites = sous_unites(unite.pk) if unite else None
    releve = releves.releve_de(debut)
    fige = releve is not None and releve.operation.statut != S.REJETEE
    blocage = releves.blocage(debut)
    if fige:
        lignes = list(releve.lignes.all())
        du_mois = [li for li in lignes if li.mois == debut]
        corrections = [li for li in lignes if li.mois != debut]
        heures = [li for li in releve.heures.all() if li.mois == debut]
        corrections_heures = [li for li in releve.heures.all() if li.mois != debut]
    else:
        du_mois = releves.lignes_du_mois(debut)
        corrections = [] if blocage else releves.corrections(debut)
        heures = releves.heures_du_mois(debut)
        corrections_heures = [] if blocage else releves.corrections_heures(debut)
    return {
        "mois": debut.strftime("%Y-%m"),
        "debut": debut,
        "fin": fin_du_mois(debut),
        "base": Parametre.valeur_au(Cle.JOURS_BASE_PAIE, debut),
        "fige": fige,
        "releve": releve_json(releve),
        "peut_soumettre": not blocage and user.has_perm("agents.soumettre_releve_absences"),
        "blocage": blocage,
        "lignes": grouper_absences(du_mois, unites),
        "corrections": grouper_absences(corrections, unites),
        "en_attente": en_attente(debut, unites),
        "heures": grouper_heures(heures, unites),
        "corrections_heures": grouper_heures(corrections_heures, unites),
        "heures_en_attente": heures_en_attente(debut, unites),
    }


class AbsencesPaieView(APIView):
    """D19: the « Relevé pour la paie » page."""

    permission_classes = [AbsencesPaiePermission]

    def get(self, request):
        data = PlanningSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        debut = data.validated_data.get("mois") or timezone.localdate().replace(day=1)
        try:
            return Response(absences_paie(debut, data.validated_data.get("unite"), request.user))
        except ParametreManquant as error:
            raise serializers.ValidationError({"mois": [str(error)]}) from error


class MoisSerializer(PlanningSerializer):
    mois = serializers.CharField()
    unite = None


class SoumettreReleveView(APIView):
    """D7: the whole month, whatever service the page shows (D20)."""

    permission_classes = [AbsencesPaiePermission]

    def post(self, request):
        data = MoisSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        mois = data.validated_data["mois"]
        try:
            releves.soumettre(mois, request_author(request))
            corps = absences_paie(mois, None, request.user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        except ParametreManquant as error:
            raise serializers.ValidationError({"mois": [str(error)]}) from error
        return Response(corps, status=status.HTTP_201_CREATED)
