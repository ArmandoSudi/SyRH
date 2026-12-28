"""Who has no medical cover for a time (specs/2026-12-28-exclusions-agent-share D1 to D6). The only
writer of `Exclusion`; bons.py asks it before every voucher."""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Prefetch, Q

from apps.agents.models import Agent, Conjoint, Enfant, validee
from apps.referentiels.models import fr
from apps.validations import services
from apps.validations.models import (
    EXCLUSIONS_SOINS,
    Operation,
    StatutOperation,
    TypeOperation,
)
from apps.validations.serializers import nom_agent

from .models import EXCLUSION_DATES, EXCLUSION_FAMILLE, Exclusion

VERROU = 0x53795248_0710  # pg_advisory_xact_lock key: "SyRH" + 7.10
DEBUT_OBLIGATOIRE = "Indiquez le premier jour."
FIN_OBLIGATOIRE = "Indiquez le dernier jour."
MOTIF_OBLIGATOIRE = "Indiquez le motif de l'exclusion."
CHEVAUCHE = "Une exclusion de cette personne existe déjà à partir du {debut}."
PAS_VALIDEE = "Cette exclusion n'est pas validée : elle ne compte pas."
FIN_PLUS_TARD = "Cette exclusion finit déjà le {fin} : sa fin ne peut que s'avancer."
FIN_AVANT = "Le dernier jour ne peut pas précéder le {debut}."


def avec_exclusions(agents):
    """The agents with what refus() reads: one query more."""
    return agents.prefetch_related(
        Prefetch("exclusions", queryset=Exclusion.objects.select_related("operation"))
    )


def de(agent: Agent, dependant: Conjoint | Enfant | None) -> list[Exclusion]:
    """The validated exclusions of a person, their family's included, first day first."""
    conjoint = dependant.pk if isinstance(dependant, Conjoint) else None
    enfant = dependant.pk if isinstance(dependant, Enfant) else None
    return sorted(
        (
            e
            for e in agent.exclusions.all()
            if validee(e) and (e.famille or (e.conjoint_id, e.enfant_id) == (conjoint, enfant))
        ),
        key=lambda e: e.date_debut,
    )


def refus(agent: Agent, dependant: Conjoint | Enfant | None, jour: date) -> str:
    """Why a person is excluded on a day, or "" (D5)."""
    for e in de(agent, dependant):
        if e.date_debut <= jour and (e.date_fin is None or jour <= e.date_fin):
            jusque = f" jusqu'au {fr(e.date_fin)}" if e.date_fin else ""
            return f"Exclusion de la prise en charge depuis le {fr(e.date_debut)}{jusque}."
    return ""


@transaction.atomic
def saisir(
    auteur, agent: Agent, dependant, famille: bool, debut: date | None, fin: date | None, motif: str
) -> Exclusion:
    """An exclusion, submitted to the author's superior (D3)."""
    motif = " ".join((motif or "").split())
    erreurs = {}
    if famille and dependant is not None:
        erreurs["beneficiaire"] = [EXCLUSION_FAMILLE]
    if debut is None:
        erreurs["date_debut"] = [DEBUT_OBLIGATOIRE]
    elif fin is not None and fin < debut:
        erreurs["date_fin"] = [EXCLUSION_DATES]
    if not motif:
        erreurs["motif"] = [MOTIF_OBLIGATOIRE]
    if erreurs:
        raise ValidationError(erreurs)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    exclusion = Exclusion(
        agent=agent, famille=famille, date_debut=debut, date_fin=fin, motif=motif,
        conjoint=dependant if isinstance(dependant, Conjoint) else None,
        enfant=dependant if isinstance(dependant, Enfant) else None,
        cree_par=auteur, modifie_par=auteur,
    )  # fmt: skip
    exclusion.clean()
    _verifier_libre(exclusion)
    exclusion.operation = Operation.objects.create(
        type_operation=TypeOperation.EXCLUSION_SOINS, agent=agent, auteur=auteur,
        cree_par=auteur, modifie_par=auteur,
    )  # fmt: skip
    exclusion.full_clean()
    exclusion.save()
    exclusion.operation = services.soumettre(exclusion.operation, auteur)
    return exclusion


def _verifier_libre(e: Exclusion) -> None:
    """D6: the same person, and the same days."""
    autres = Exclusion.objects.exclude(operation__statut=StatutOperation.REJETEE).filter(
        Q(date_fin__isnull=True) | Q(date_fin__gte=e.date_debut),
        agent=e.agent, famille=e.famille, conjoint=e.conjoint, enfant=e.enfant,
    )  # fmt: skip
    if e.date_fin:
        autres = autres.filter(date_debut__lte=e.date_fin)
    if deja := autres.first():
        raise ValidationError({"date_debut": [CHEVAUCHE.format(debut=fr(deja.date_debut))]})


@transaction.atomic
def mettre_fin(exclusion: Exclusion, fin: date | None, auteur) -> Exclusion:
    """A last day, or an earlier one, at once (D4)."""
    e = Exclusion.objects.select_for_update().get(pk=exclusion.pk)
    if not validee(e):
        raise ValidationError(PAS_VALIDEE)
    if fin is None:
        raise ValidationError({"date_fin": [FIN_OBLIGATOIRE]})
    if fin < e.date_debut:
        raise ValidationError({"date_fin": [FIN_AVANT.format(debut=fr(e.date_debut))]})
    if e.date_fin is not None and fin >= e.date_fin:
        raise ValidationError({"date_fin": [FIN_PLUS_TARD.format(fin=fr(e.date_fin))]})
    e.date_fin, e.modifie_par = fin, auteur
    e.save()
    return e


def personne(e: Exclusion) -> str:
    """Who, in the words of the screens."""
    if e.famille:
        return "L'agent et toute sa famille"
    return nom_agent(e.dependant or e.agent)


def pour_validations(operations) -> dict[int, dict]:
    """By operation, the exclusion « Validations » shows to who may read it."""
    return {
        op.pk: {
            "personne": personne(e),
            "date_debut": e.date_debut,
            "date_fin": e.date_fin,
            "motif": e.motif,
        }
        for op in operations
        if op.type_operation in EXCLUSIONS_SOINS
        for e in [op.exclusion_soins]
    }
