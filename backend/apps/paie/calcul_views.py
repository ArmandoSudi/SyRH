"""The month's calculation, read only and computed at each call (base salary D11 to D15):
Rémunération, its chef and the Direction RH. A closed month has no figures here, since none were
stored for it (D13). The seniority bonus and the gross total follow
specs/2026-12-15-seniority-bonus (D7, D9); the housing and the transport withheld,
specs/2026-12-15-housing-transport (D10, D11); the family allowances and the school bonus,
specs/2026-12-15-family-allowances (D10, D12): how many dependants, never their names; the
deductions, the net pay and the employer shares, specs/2026-12-15-deductions (D12 to D15); the
overtime, the interims, the deductions by decision and the corrections of the statement,
specs/2026-12-15-variable-items (D6, D7, D20, D24, D25): of a sanction, only the dates, the rate and
the amount."""

from django.http import Http404
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.agents.models import Agent
from apps.referentiels.models import EffetPaie, ParametreManquant, TrancheHeures
from apps.validations.serializers import nom_agent

from .cotisations import Cotisation
from .models import EtatPeriode, PeriodePaie
from .prestation import SANS_TRANSPORT, Periode, Prestation, Scolarite, calculer
from .variables import Correction, Variables
from .views import MoisSerializer

MOIS_CLOTURE = "Ce mois est clôturé : son calcul n'a pas été enregistré, il n'est plus affiché."
TOTAUX = (
    "salaire_base", "prime_anciennete", "prime_interim", "heures_sup", "allocations",
    "prime_scolarite", "total_brut",
    "logement", "transport", "transport_retenu", "retenue", "prestation",
    "retenue_decision", "total_retenues", "net",
)  # fmt: skip


class CalculPermission(BasePermission):
    message = "Vous ne pouvez pas voir le calcul de la paie."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.has_perm(module_permission("paie"))
            and user.has_perm("paie.view_calcul")
        )


def _texte(montant) -> str | None:
    return None if montant is None else str(montant)


def _effet(effet: str) -> str:
    """What SyRH applies: sickness withholds the transport only (transport D6, D11)."""
    return EffetPaie(EffetPaie.TRANSPORT_RETENU if effet in SANS_TRANSPORT else effet).label


def _ligne(p: Prestation) -> dict:
    return {
        "agent": p.agent.pk,
        "matricule": p.agent.matricule,
        "agent_nom": nom_agent(p.agent),
        "grade": p.grade.code if p.grade else None,
        "jours_dus": p.jours_dus,
        "jours_absence": p.jours_absence,
        "jours_sans_transport": p.jours_sans_transport,
        "salaire_base": _texte(p.salaire_base),
        "prime_anciennete": _texte(p.prime_anciennete),
        "prime_interim": _texte(p.prime_interim),
        "heures_sup": _texte(p.heures_sup),
        "allocations": _texte(p.allocations),
        "prime_scolarite": _texte(p.prime_scolarite),
        "total_brut": _texte(p.total_brut),
        "logement": _texte(p.logement),
        "transport": _texte(p.transport),
        "transport_retenu": _texte(p.transport_retenu),
        "retenue": _texte(p.retenue),
        "prestation": _texte(p.prestation),
        "retenue_decision": _texte(p.retenue_decision),
        "cnss_en_attente": not p.numero_cnss,
        "total_retenues": _texte(p.total_retenues),
        "net": _texte(p.net),
        "problemes": p.problemes,
    }


def _periode(p: Periode) -> dict:
    return {
        "du": p.du,
        "au": p.au,
        "grades": [grade.code for grade in p.grades],
        "salaire_mensuel": _texte(p.salaire_mensuel),
        "anciennete_annuelle": _texte(p.anciennete_annuelle),
        "montant_enfant": _texte(p.tarif_famille.enfant),
        "montant_epouse": _texte(p.tarif_famille.epouse),
        "famille_mensuelle": _texte(p.famille_mensuelle),
        "logement_mensuel": _texte(p.logement_mensuel),
        "transport_mensuel": _texte(p.transport_mensuel),
        "jours_service": p.jours_service,
        "jours_dus": p.jours_dus,
        "jours_absence": p.jours_absence,
        "jours_sans_transport": p.jours_sans_transport,
        "salaire_base": _texte(p.salaire_base),
        "prime_anciennete": _texte(p.prime_anciennete),
        "allocations": _texte(p.allocations),
        "logement": _texte(p.logement),
        "transport": _texte(p.transport),
        "transport_retenu": _texte(p.transport_retenu),
        "retenue": _texte(p.retenue),
    }


def _cotisation(c: Cotisation) -> dict:
    return {
        "code": c.rubrique.code,
        "libelle": c.rubrique.libelle,
        "base": _texte(c.base),
        "taux": _texte(c.taux),
        "montant": _texte(c.montant),
        "en_attente": c.en_attente,
    }


def _par_rubrique(lignes: list[Prestation], champ: str) -> list[dict]:
    """The total of each item, in their order; no total for a share without a rate (D13)."""
    colonnes = zip(*(getattr(p, champ) for p in lignes), strict=True)
    return [
        {
            "code": c[0].rubrique.code,
            "libelle": c[0].rubrique.libelle,
            "montant": None if c[0].montant is None else f"{sum(x.montant for x in c):.2f}",
        }
        for c in colonnes
    ]


def _scolarite(s: Scolarite | None) -> dict | None:
    if s is None:
        return None
    return {
        "enfants": s.enfants,
        "montant": _texte(s.montant),
        "grade": s.grade.code if s.grade else None,
    }


def _correction(c: Correction) -> dict:
    """What the statement changes to an earlier month (variable items D6)."""
    return {
        "mois": c.mois.strftime("%Y-%m"),
        "jours": [{"effet": _effet(effet), "jours": n} for effet, n in c.jours.items()],
        "heures": [
            {"tranche": TrancheHeures(tranche).label, "minutes": n}
            for tranche, n in c.minutes.items()
        ],
    }


def _sans_service(variables: Variables, lignes: list[Prestation]) -> list[dict]:
    """The overtime of agents with no day in service in the month, which it does not pay (D7)."""
    minutes = variables.sans_service(p.agent.pk for p in lignes)
    return [
        {"agent": a.pk, "matricule": a.matricule, "agent_nom": nom_agent(a),
         "minutes": minutes[a.pk]}
        for a in Agent.objects.filter(pk__in=minutes)
    ]  # fmt: skip


class CalculView(APIView):
    """GET ?mois=YYYY-MM: a row per agent, by name, with the totals of those computed."""

    permission_classes = [CalculPermission]

    def calculer(self, request, agents=None) -> tuple[PeriodePaie, Variables, list[Prestation]]:
        filtre = MoisSerializer(data=request.query_params)
        filtre.is_valid(raise_exception=True)
        periode = (
            PeriodePaie.objects.select_related("scolarite")
            .prefetch_related("clotures__operation")
            .filter(mois=filtre.validated_data["mois"])
            .first()
        )
        if periode is None:
            raise Http404
        if periode.etat == EtatPeriode.CLOTUREE:
            raise serializers.ValidationError({"mois": [MOIS_CLOTURE]})
        try:
            variables = Variables(periode.mois, agents)
            return periode, variables, calculer(periode.mois, agents, variables)
        except ParametreManquant as error:
            raise serializers.ValidationError({"mois": [str(error)]}) from error

    def get(self, request):
        periode, variables, lignes = self.calculer(request)
        calculees = [p for p in lignes if not p.problemes]
        return Response({
            "mois": periode.mois.strftime("%Y-%m"),
            "etat": periode.etat,
            "scolarite": hasattr(periode, "scolarite"),
            "source": variables.source,
            "corrections": len(variables.corrections),
            "heures_sans_service": _sans_service(variables, lignes),
            "agents": [_ligne(p) for p in lignes],
            "problemes": len(lignes) - len(calculees),
            "total": {
                champ: f"{sum(getattr(p, champ) for p in calculees):.2f}"
                for champ in TOTAUX
            },
            "affiliations_en_attente": sum(not p.numero_cnss for p in lignes),
            "retenues": _par_rubrique(calculees, "retenues"),
            "patronales": _par_rubrique(calculees, "patronales"),
        })  # fmt: skip


class CalculAgentView(CalculView):
    """GET <agent>/?mois=: the same row, with its periods and its absences."""

    def get(self, request, pk):
        _, variables, lignes = self.calculer(request, [pk])
        if not lignes:
            raise Http404
        p = lignes[0]
        return Response({
            **_ligne(p),
            "base": p.base,
            "annees": p.annees,
            "famille": {
                "au": p.famille.au, "enfants": p.famille.enfants, "epouse": p.famille.epouse,
            },
            "scolarite": _scolarite(p.scolarite),
            "numero_cnss": p.numero_cnss,
            "base_cotisations": _texte(p.base_cotisations),
            "retenues": [_cotisation(c) for c in p.retenues],
            "patronales": [_cotisation(c) for c in p.patronales],
            "source": variables.source,
            "taux_horaire": None if p.taux_horaire is None else f"{p.taux_horaire:.4f}",
            "heures": [
                {
                    "tranche": TrancheHeures(h.tranche).label, "minutes": h.minutes,
                    "majoration": h.majoration, "montant": _texte(h.montant),
                }
                for h in p.heures
            ],
            "interims": [
                {
                    "du": i.du, "au": i.au, "mensuel": _texte(i.mensuel), "jours": i.jours,
                    "montant": _texte(i.montant),
                }
                for i in p.interims
            ],
            "decisions": [
                {
                    "du": d.du, "au": d.au, "taux": d.taux, "jours": d.jours,
                    "montant": _texte(d.montant), "reduite": d.reduite,
                }
                for d in p.decisions
            ],
            "corrections": [_correction(c) for c in p.corrections],
            "jours_service": p.jours_service,
            "periodes": [_periode(periode) for periode in p.periodes],
            "absences": [
                {**absence, "effet": _effet(absence["effet_paie"])}
                for absence in p.absences
            ],
        })  # fmt: skip
