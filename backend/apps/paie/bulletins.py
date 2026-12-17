"""Saving a month's figures with its closing (payroll run D1 to D11, specs/2026-12-16-payroll-run):
a BulletinPaie per agent and its lines, in bulk. The audit entry is that of the closing, which
carries the number of agents and the totals."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import VALIDEE, Affectation
from apps.agents.service import dernier, par_agent
from apps.referentiels.models import Cle, Parametre, ParametreManquant
from apps.validations.serializers import nom_agent

from .calcul_mois import PaieDuMois
from .lignes import RubriquesParRole, lignes_du_bulletin
from .models import (
    BulletinPaie,
    CloturePaie,
    LigneBulletin,
    RappelPaie,
)
from .prestation import Prestation
from .reponses import reponse_agent, reponse_mois

A_COMPLETER = "{nombre} à compléter avant la clôture : {agents}. Voyez « Paie › Calcul »."
CITES = 5
LOT = 1000


def calculer(mois: date) -> PaieDuMois:
    """The month to save, or why it cannot be (D2)."""
    try:
        paie = PaieDuMois.calculer(mois)
    except ParametreManquant as error:
        raise ValidationError(str(error)) from error
    if incompletes := paie.incompletes:
        cites = [p.agent.matricule for p in incompletes[:CITES]]
        suite = "…" if len(incompletes) > CITES else ""
        raise ValidationError(
            A_COMPLETER.format(
                nombre=f"{len(incompletes)} agent{'s' if len(incompletes) > 1 else ''}",
                agents=", ".join(cites) + suite,
            )
        )
    return paie


def chiffres(paie: PaieDuMois) -> dict:
    """The fields of the closing (D9, D11, D23)."""

    def somme(champ):
        return sum((getattr(p, champ) for p in paie.lignes), Decimal("0.00"))

    return {
        "nombre_agents": len(paie.lignes),
        "total_brut": somme("total_brut"),
        "total_retenues": somme("total_retenues"),
        "net": somme("net"),
        "jours_mois": Parametre.valeur_au(Cle.JOURS_BASE_PAIE, paie.mois),
        "calcul": reponse_mois(paie),
    }


def construire(paie: PaieDuMois, auteur=None) -> list[tuple[BulletinPaie, list[LigneBulletin]]]:
    """The payslips of the agents computed, with their lines, none saved: those of the closing, and
    those the control report compares (control report D3)."""
    qui = {"cree_par": auteur, "modifie_par": auteur}
    fin = fin_du_mois(paie.mois)
    roles = RubriquesParRole(paie.mois, fin)
    payes = paie.calculees
    affectations = par_agent(
        Affectation.objects.filter(
            VALIDEE, agent_id__in=[p.agent.pk for p in payes], date_effet__lte=fin
        )
        .select_related("unite", "fonction")
        .order_by("date_effet", "pk")
    )
    resultat = []
    for p in payes:
        affectation = dernier(affectations.get(p.agent.pk, []), p.dernier_jour)
        bulletin = BulletinPaie(
            detail=reponse_agent(paie.variables.source, p),
            decompte=p.reglement.decompte if p.reglement else None, **qui,
            **identite(p, affectation), **totaux(p),
        )  # fmt: skip
        rappels = {
            id(r): RappelPaie(
                bulletin=bulletin, mois=r.mois, detail=r.detail,
                causes=[c.reponse() for c in r.constats], **qui,
            )
            for r in p.rappels
        }  # fmt: skip
        lignes = [
            LigneBulletin(
                bulletin=bulletin, rappel=rappels.get(id(li.rappel)), **qui, **li.champs()
            )
            for li in lignes_du_bulletin(p, paie.mois, roles)
        ]
        resultat.append((bulletin, lignes))
    return resultat


def enregistrer(
    cloture: CloturePaie, construits: list[tuple[BulletinPaie, list[LigneBulletin]]]
) -> None:
    """Call it in the transaction of the submission, right after the closing is created."""
    for bulletin, _ in construits:
        bulletin.cloture = cloture
    BulletinPaie.objects.bulk_create([b for b, _ in construits], batch_size=LOT)
    lignes, rappels = [], {}
    for bulletin, siennes in construits:
        for ligne in siennes:
            ligne.bulletin = bulletin  # its number is known now
            lignes.append(ligne)
            if ligne.rappel is not None:
                ligne.rappel.bulletin = bulletin
                rappels[id(ligne.rappel)] = ligne.rappel
    RappelPaie.objects.bulk_create(rappels.values(), batch_size=LOT)
    for ligne in lignes:
        ligne.rappel = ligne.rappel  # the same
    LigneBulletin.objects.bulk_create(lignes, batch_size=LOT)


def identite(p: Prestation, affectation: Affectation | None) -> dict:
    """Who the agent was, as the payslip will print it again (D6)."""
    return {
        "agent": p.agent,
        "matricule": p.agent.matricule,
        "nom": nom_agent(p.agent),
        "numero_cnss": p.numero_cnss,
        "date_engagement": p.agent.date_engagement,
        "annees": p.annees,
        "grade": p.echelon.grade,
        "grade_code": p.echelon.grade.code,
        "grade_nom": p.echelon.grade.nom,
        "echelon": p.echelon.numero,
        "fonction": affectation.fonction.nom if affectation else "",
        "unite": affectation.unite if affectation else None,
        "unite_nom": affectation.unite.nom if affectation else "",
        "epouse": p.famille.epouse,
        "enfants": p.famille.enfants,
    }


def totaux(p: Prestation) -> dict:
    return {
        "jours_dus": p.jours_dus,
        "base_cotisations": p.base_cotisations,
        "total_brut": p.total_brut,
        "avantages": p.avantages,
        "total_retenues": p.total_retenues,
        "net": p.net,
    }
