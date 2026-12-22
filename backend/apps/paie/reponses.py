"""What « Calcul » answers for a month and for an agent: built live, or at the submission of the
closing, which saves it (payroll run D9, specs/2026-12-16-payroll-run).

The amounts follow the calculation's decisions. Of the family, how many dependants and never their
names (family D12); of a sanction, only the dates, the rate and the amount (variable items D20)."""

import json
from collections import defaultdict
from typing import TYPE_CHECKING

from django.core.serializers.json import DjangoJSONEncoder

from apps.agents.models import Agent
from apps.referentiels.models import EffetPaie, TrancheHeures
from apps.validations.serializers import nom_agent

from .cotisations import Cotisation
from .elements import Element, Saisies
from .models import NatureRubrique
from .prestation import SANS_TRANSPORT, Periode, Prestation, Scolarite, TropPercu
from .rattrapage import Rattrapage
from .variables import Correction, Variables

if TYPE_CHECKING:
    from .calcul_mois import PaieDuMois
    from .prets import RetenuePret
    from .rappels import Rappel

TOTAUX = (
    "salaire_base", "prime_anciennete", "prime_interim", "heures_sup", "allocations",
    "prime_scolarite", "autres_gains", "total_brut",
    "logement", "transport", "transport_retenu", "autres_avantages", "retenue", "prestation",
    "retenue_decision", "autres_retenues", "rattrapage_cnss",
    "total_rappels", "retenue_trop_percu", "retenue_prets", "total_decompte",
    "total_retenues", "net",
)  # fmt: skip

# What the table shows of an agent; the rest is in the detail.
LIGNE = (
    "agent", "matricule", "agent_nom", "grade", "jours_dus", "jours_absence",
    "jours_sans_transport", *TOTAUX, "cnss_en_attente", "problemes",
)  # fmt: skip


def simple(detail: dict) -> dict:
    """The detail as it reads once saved."""
    return json.loads(json.dumps(detail, cls=DjangoJSONEncoder))


def _texte(montant) -> str | None:
    return None if montant is None else str(montant)


def _effet(effet: str) -> str:
    """What SyRH applies: sickness withholds the transport only (transport D6, D11)."""
    return EffetPaie(EffetPaie.TRANSPORT_RETENU if effet in SANS_TRANSPORT else effet).label


def reponse_ligne(p: Prestation) -> dict:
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
        "autres_gains": _texte(p.autres_gains),
        "total_brut": _texte(p.total_brut),
        "logement": _texte(p.logement),
        "transport": _texte(p.transport),
        "transport_retenu": _texte(p.transport_retenu),
        "autres_avantages": _texte(p.autres_avantages),
        "retenue": _texte(p.retenue),
        "prestation": _texte(p.prestation),
        "retenue_decision": _texte(p.retenue_decision),
        "autres_retenues": _texte(p.autres_retenues),
        "rattrapage_cnss": _texte(p.rattrapage_cnss),
        "total_rappels": _texte(p.total_rappels),
        "retenue_trop_percu": _texte(p.retenue_trop_percu),
        "retenue_prets": _texte(p.retenue_prets),
        "total_decompte": _texte(p.total_decompte),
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


def _rattrapage(r: Rattrapage) -> dict:
    return {
        "mois": r.mois.strftime("%Y-%m"),
        "libelle": r.rubrique.libelle,
        "base": _texte(r.base),
        "taux": _texte(r.taux),
        "montant": _texte(r.montant),
    }


def _rappel(r: "Rappel") -> dict:
    """What the pay settles of a closed month (retroactive adjustments D18)."""
    return {
        "mois": r.mois.strftime("%Y-%m"),
        "net": _texte(r.net),
        "lignes": [
            {
                "code": li.rubrique.code,
                "libelle": li.rubrique.libelle,
                "nature": li.nature,
                "montant": _texte(li.montant),
                "base": _texte(li.base),
                "taux": _texte(li.taux),
                "en_attente": li.en_attente,
            }
            for li in r.lignes
        ],
        "causes": [c.reponse() for c in r.constats],
    }


def _trop_percu(t: TropPercu | None) -> dict | None:
    if t is None:
        return None
    return {champ: _texte(getattr(t, champ)) for champ in ("avant", "repris", "reporte", "reste")}


def libelle_pret(pret) -> str:
    """« Prêt bancaire B2 » names the bank that lent (bank loan deductions D17)."""
    nom = pret.get_nature_display()
    return f"{nom} {pret.banque.code}" if pret.banque_id else nom


def _pret(r: "RetenuePret") -> dict:
    """A loan in the agent's month, withheld or not (advances and loans D17)."""
    return {
        "pret": r.pret.pk,
        "nature": r.pret.nature,
        "libelle": libelle_pret(r.pret),
        "total": _texte(r.pret.montant),
        "du": _texte(r.du),
        "avant": _texte(r.avant),
        "montant": _texte(r.montant),
        "reste": _texte(r.reste),
        "suspendu": r.suspendu,
        "reduite": r.reduite,
        "solde": r.solde,
    }


def _decompte(p: Prestation) -> dict | None:
    """The final settlement the month pays (final settlement D16): its lines are in `elements`."""
    if p.reglement is None:
        return None
    return {
        "decompte": p.reglement.decompte.pk,
        "sortie": p.reglement.sortie.date_sortie,
        "reste_du": _texte(p.reste_du),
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


def _element(e: Element) -> dict:
    return {
        "code": e.rubrique.code,
        "libelle": e.rubrique.libelle,
        "nature": e.rubrique.nature,
        "du": e.du,
        "au": e.au,
        "jours": e.jours,
        "motif": e.motif,
        "decompte": e.decompte,
        **{
            champ: _texte(getattr(e, champ))
            for champ in ("mensuel", "base", "taux", "quantite", "taux_unitaire", "montant")
        },
    }


def _par_element(lignes: list[Prestation]) -> list[dict]:
    """The total of each added item, which only some agents have, in payslip order (D27). None
    when the amount of a grade is missing, for an employer share."""
    groupes: dict[int, list[Element]] = defaultdict(list)
    for p in lignes:
        for e in p.elements:
            groupes[e.rubrique.pk].append(e)
    rang = NatureRubrique.values.index
    totaux = sorted(
        groupes.values(),
        key=lambda g: (rang(g[0].rubrique.nature), g[0].rubrique.ordre, g[0].rubrique.code),
    )
    return [
        {
            "code": g[0].rubrique.code,
            "libelle": g[0].rubrique.libelle,
            "nature": g[0].rubrique.nature,
            "montant": None
            if any(e.montant is None for e in g)
            else f"{sum(e.montant for e in g):.2f}",
        }
        for g in totaux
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
    minutes = variables.sans_service(p.agent.pk for p in lignes if p.jours_service)
    return [
        {"agent": a.pk, "matricule": a.matricule, "agent_nom": nom_agent(a),
         "minutes": minutes[a.pk]}
        for a in Agent.objects.filter(pk__in=minutes)
    ]  # fmt: skip


def _saisies_sans_service(saisies: Saisies, lignes: list[Prestation]) -> list[dict]:
    """The entries of agents with no day in service in the month, which it does not pay (D25)."""
    return [
        {"agent": s.agent_id, "matricule": s.agent.matricule, "agent_nom": nom_agent(s.agent),
         "rubrique": s.rubrique.libelle, "montant": _texte(s.total)}
        for s in saisies.sans_service(p.agent.pk for p in lignes if p.jours_service)
    ]  # fmt: skip


def reponse_mois(paie: "PaieDuMois") -> dict:
    """The month without its agents: where its figures come from, and its totals."""
    calculees = paie.calculees
    return {
        "mois": paie.mois.strftime("%Y-%m"),
        "scolarite": paie.scolarite,
        "source": paie.variables.source,
        "corrections": len(paie.variables.corrections),
        "rappels": sum(bool(p.rappels) for p in calculees),
        "rappels_sans_paie": paie.rappels_sans_paie,
        "rappels_double_paie": paie.rappels_double_paie,
        "decomptes": sum(p.reglement is not None for p in calculees),
        "heures_sans_service": _sans_service(paie.variables, paie.lignes),
        "saisies_sans_service": _saisies_sans_service(paie.saisies, paie.lignes),
        "problemes": len(paie.lignes) - len(calculees),
        "total": {
            champ: f"{sum(getattr(p, champ) for p in calculees):.2f}"
            for champ in TOTAUX
        },
        "affiliations_en_attente": sum(not p.numero_cnss for p in paie.lignes),
        "retenues": _par_rubrique(calculees, "retenues"),
        "patronales": _par_rubrique(calculees, "patronales"),
        "elements": _par_element(calculees),
    }  # fmt: skip


def reponse_agent(source: str, p: Prestation) -> dict:
    """The agent's row, with its periods, its lines and its absences."""
    return {
        **reponse_ligne(p),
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
        "elements": [_element(e) for e in p.elements],
        "rattrapages": [_rattrapage(r) for r in p.rattrapages],
        "rattrapages_reportes": [_rattrapage(r) for r in p.reportes],
        "rappels": [_rappel(r) for r in p.rappels],
        "trop_percu": _trop_percu(p.trop_percu),
        "prets": [_pret(r) for r in p.prets],
        "decompte": _decompte(p),
        "source": source,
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
    }  # fmt: skip
