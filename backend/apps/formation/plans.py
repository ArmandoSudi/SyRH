"""The yearly training plan, its needs and its budget (specs/2026-12-28-training-plan). The only
writer of `PlanFormation`, `LignePlan` and of what becomes of a `Besoin`."""

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Count, Sum

from apps.validations import services
from apps.validations.models import (
    INSCRIPTIONS_FORMATION,
    PLANS_FORMATION,
    Operation,
    StatutOperation,
    TypeOperation,
)

from .models import (
    PLAN_FIGE,
    UNE_FOIS,
    VALIDEES,
    Besoin,
    EtatSession,
    Inscription,
    LignePlan,
    PlanFormation,
    Session,
)
from .sessions import _motif

VERROU = 0x53795248_0805  # pg_advisory_xact_lock key: "SyRH" + 8.5
EN_PREPARATION = "La version {numero} du plan {annee} n'est pas encore approuvée."
PLAN_VIDE = "Le plan ne contient aucune formation."
COUT_MANQUANT = "Indiquez le coût prévu de : {formations}."
HORS_PLAN = "Cette formation n'est pas au plan approuvé de {annee}."
SANS_PLAN = "Aucun plan de formation n'est approuvé pour {annee}."
ZERO = Decimal(0)


def _versions(annee: int):
    return (
        PlanFormation.objects.filter(annee=annee)
        .select_related("operation")
        .prefetch_related("lignes__formation")
        .order_by("-numero")
    )


def en_vigueur(annee: int) -> PlanFormation | None:
    """The last approved version (D6)."""
    return _versions(annee).filter(operation__statut=StatutOperation.VALIDEE).first()


def en_preparation(annee: int) -> PlanFormation | None:
    """The version not approved yet, rejected ones included (D7)."""
    return _versions(annee).exclude(operation__statut=StatutOperation.VALIDEE).first()


def _verrouiller(plan: PlanFormation | None = None) -> PlanFormation | None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    if plan is None:
        return None
    plan = PlanFormation.objects.select_related("operation").get(pk=plan.pk)
    if not plan.modifiable:
        raise ValidationError(PLAN_FIGE)
    return plan


@transaction.atomic
def creer(annee: int, auteur) -> PlanFormation:
    """A new version: the lines in force, then the needs they do not cover (D4, D6)."""
    _verrouiller()
    if attente := en_preparation(annee):
        raise ValidationError(EN_PREPARATION.format(numero=attente.numero, annee=annee))
    ancien = en_vigueur(annee)
    operation = Operation.objects.create(
        type_operation=TypeOperation.PLAN_FORMATION, auteur=auteur, cree_par=auteur,
        modifie_par=auteur,
    )  # fmt: skip
    plan = PlanFormation(annee=annee, numero=ancien.numero + 1 if ancien else 1,
                         operation=operation, cree_par=auteur, modifie_par=auteur)  # fmt: skip
    plan.full_clean()
    plan.save()
    for ligne in ancien.lignes.all() if ancien else []:
        _ligne(plan, auteur, formation_id=ligne.formation_id, agents=ligne.agents,
               cout=ligne.cout, trimestre=ligne.trimestre)  # fmt: skip
    _ajouter_besoins(plan, auteur)
    return plan


def _ligne(plan: PlanFormation, auteur, **champs) -> None:
    ligne = LignePlan(plan=plan, cree_par=auteur, modifie_par=auteur, **champs)
    ligne.full_clean()
    ligne.save()


def _ajouter_besoins(plan: PlanFormation, auteur) -> int:
    besoins = (
        Besoin.objects.filter(annee=plan.annee, motif_ecart="")
        .exclude(formation__in=plan.lignes.values("formation"))
        .order_by("formation")
        .values("formation")
        .annotate(n=Sum("agents"))
    )
    for besoin in besoins:
        _ligne(plan, auteur, formation_id=besoin["formation"], agents=besoin["n"])
    return len(besoins)


@transaction.atomic
def ajouter_besoins(plan: PlanFormation, auteur) -> int:
    """The needs the plan does not cover yet, one line per training (D4); how many."""
    return _ajouter_besoins(_verrouiller(plan), auteur)


@transaction.atomic
def enregistrer(plan: PlanFormation, lignes: list[dict], auteur) -> None:
    """The lines of a plan in preparation, all at once (D3): `formation`, `agents`, `cout`,
    `trimestre`."""
    plan = _verrouiller(plan)
    if len({ligne["formation"].pk for ligne in lignes}) < len(lignes):
        raise ValidationError({"lignes": [UNE_FOIS]})
    anciennes = {ligne.formation_id: ligne for ligne in plan.lignes.all()}
    for champs in lignes:
        ligne = anciennes.pop(champs["formation"].pk, None)
        if ligne is None:
            _ligne(plan, auteur, **champs)
            continue
        for nom, valeur in champs.items():
            setattr(ligne, nom, valeur)
        ligne.modifie_par = auteur
        ligne.full_clean()
        ligne.save()
    for retiree in anciennes.values():
        retiree.delete()


@transaction.atomic
def soumettre(plan: PlanFormation, auteur) -> None:
    """To the superior of whoever submits it, who becomes its author (D5)."""
    operation = _verrouiller(plan).operation
    if operation.auteur_id != auteur.pk:
        operation.auteur = operation.modifie_par = auteur
        operation.save()
    services.soumettre(operation, auteur)


def verifier_plan(operation: Operation) -> list[str]:
    if operation.type_operation not in PLANS_FORMATION:
        return []
    lignes = list(operation.plan_formation.lignes.select_related("formation"))
    if not lignes:
        return [PLAN_VIDE]
    sans_cout = [ligne.formation.intitule for ligne in lignes if ligne.cout is None]
    return [COUT_MANQUANT.format(formations=", ".join(sans_cout))] if sans_cout else []


def approbation_inscription(operation: Operation) -> str:
    """Why an enrolment needs the Direction RH, or "" (D11)."""
    if operation.type_operation not in INSCRIPTIONS_FORMATION:
        return ""
    session = operation.inscription_formation.session
    annee = session.date_debut.year
    plan = en_vigueur(annee)
    if plan is None:
        return SANS_PLAN.format(annee=annee)
    if any(ligne.formation_id == session.formation_id for ligne in plan.lignes.all()):
        return ""
    return HORS_PLAN.format(annee=annee)


@transaction.atomic
def ecarter(besoin: Besoin, motif: str, auteur) -> Besoin:
    besoin.motif_ecart = _motif(motif)
    besoin.modifie_par = auteur
    besoin.save()
    return besoin


@transaction.atomic
def reprendre(besoin: Besoin, auteur) -> Besoin:
    besoin.motif_ecart = ""
    besoin.modifie_par = auteur
    besoin.save()
    return besoin


def suivi(annee: int) -> dict:
    """The approved budget against the year's sessions (D8, D9)."""
    plan = en_vigueur(annee)
    prevues = {ligne.formation_id: ligne for ligne in plan.lignes.all()} if plan else {}
    lignes: dict[int, dict] = {}

    def ligne(formation) -> dict:
        prevue = prevues.get(formation.pk)
        return lignes.setdefault(formation.pk, {
            "formation": formation.pk,
            "intitule": formation.intitule,
            "au_plan": prevue is not None,
            "trimestre": prevue.trimestre if prevue else None,
            "agents_prevus": prevue.agents if prevue else 0,
            "budget": (prevue.cout or ZERO) if prevue else ZERO,
            "sessions": 0, "sans_cout": 0, "agents": 0, "realise": ZERO, "engage": ZERO,
        })  # fmt: skip

    for prevue in prevues.values():
        ligne(prevue.formation)
    sessions = list(
        Session.objects.filter(date_debut__year=annee, date_annulation__isnull=True)
        .select_related("formation")
        .order_by("formation__intitule")
    )
    inscrits = dict(
        Inscription.objects.filter(VALIDEES, session__in=sessions)
        .order_by()
        .values_list("session")
        .annotate(n=Count("pk"))
    )
    for session in sessions:
        cible = ligne(session.formation)
        cible["sessions"] += 1
        cible["agents"] += inscrits.get(session.pk, 0)
        cout = session.cout_usd
        if cout is None:
            cible["sans_cout"] += 1
        else:
            finie = session.etat() == EtatSession.TERMINEE
            cible["realise" if finie else "engage"] += cout
    total = defaultdict(lambda: ZERO)
    for cible in lignes.values():
        cible["reste"] = cible["budget"] - cible["realise"] - cible["engage"]
        for champ, valeur in cible.items():
            if champ not in ("formation", "intitule", "au_plan", "trimestre"):
                total[champ] += valeur
    return {"lignes": list(lignes.values()), "total": dict(total)}


def pour_validations(operations) -> dict[int, dict]:
    """By operation, the plan « Validations » shows, with the budget it would replace."""
    resultat = {}
    for op in operations:
        if op.type_operation not in PLANS_FORMATION:
            continue
        plan = op.plan_formation
        ancien = en_vigueur(plan.annee)
        resultat[op.pk] = {
            "annee": plan.annee,
            "numero": plan.numero,
            "formations": len(plan.lignes.all()),
            "budget": plan.budget,
            "budget_en_vigueur": ancien.budget if ancien and ancien != plan else None,
        }
    return resultat
