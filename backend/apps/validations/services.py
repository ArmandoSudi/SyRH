"""Submitting, validating, approving and rejecting an operation (validation D7 to D11, D17).

Each action locks its operation, checks who may act and what state it is in,
writes a Decision and moves the status, in one transaction. Refusals are French:
PermissionDenied when the user may not act, ValidationError when the operation
cannot move. The checks of each kind of operation (pieces, for the career
events) are registered by the app that owns its rows (`verifications`).
"""

from collections.abc import Callable

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.referentiels.models import NiveauHierarchique

from . import circuit
from .models import EN_COURS, MODIFIABLES, Decision, Operation, RegleApprobation
from .models import StatutOperation as S

MOTIF_MIN = 10
DEJA_TRAITEE = "Cette saisie a déjà été traitée."
AUTEUR_SEUL = "Seul l'auteur de cette saisie peut la soumettre."
PAS_SOI_MEME = "Vous ne pouvez pas valider ni rejeter votre propre saisie."
PAS_VALIDATEUR = "Vous n'êtes pas le supérieur hiérarchique de l'auteur de cette saisie."
PAS_APPROBATEUR = "Seul le directeur peut approuver cette saisie pour la Direction RH."
MOTIF_TROP_COURT = f"Motivez le rejet en {MOTIF_MIN} caractères au moins."
NON_SOUMISE = "Seule une saisie en brouillon ou rejetée peut être soumise."

# Checks per operation: each returns the French reasons it cannot move on yet.
verifications: list[Callable[[Operation], list[str]]] = []
# Reasons an operation needs the Direction RH whatever its type's rule (annual leave D11):
# each returns a French reason, or "" when it does not apply.
approbations: list[Callable[[Operation], str]] = []


def _verrouiller(operation: Operation) -> Operation:
    return (
        Operation.objects.select_for_update(of=("self",))
        .select_related("auteur")
        .get(pk=operation.pk)
    )


def _verifier(operation: Operation) -> None:
    problemes = [p for check in verifications for p in check(operation)]
    if problemes:
        raise ValidationError(problemes)


def _decider(operation, user, etape, resultat, motif="", **extra) -> Decision:
    decision = Decision(operation=operation, etape=etape, resultat=resultat, motif=motif,
                        cree_par=user, modifie_par=user, **extra)  # fmt: skip
    decision.save()
    return decision


def _changer(operation: Operation, user, statut: str, **fields) -> None:
    operation.statut = statut
    for name, value in fields.items():
        setattr(operation, name, value)
    operation.modifie_par = user
    operation.save()


def peut_decider(operation: Operation, user, jour=None) -> bool:
    """Whether `user` may validate, approve or reject the operation now (D3, D8, D10)."""
    if user is None or operation.statut not in EN_COURS or operation.auteur_id == user.pk:
        return False
    jour = jour or timezone.localdate()
    if operation.statut == S.SOUMISE:
        candidats = circuit.validateurs(operation.auteur, jour)
    else:
        candidats = circuit.approbateurs(operation.auteur, jour)
    return any(u.pk == user.pk for u in candidats)


def _autoriser(operation: Operation, user) -> None:
    if operation.statut not in EN_COURS:
        raise ValidationError(DEJA_TRAITEE)
    if operation.auteur_id == user.pk:
        raise PermissionDenied(PAS_SOI_MEME)
    if not peut_decider(operation, user):
        raise PermissionDenied(PAS_VALIDATEUR if operation.statut == S.SOUMISE else PAS_APPROBATEUR)


@transaction.atomic
def soumettre(operation: Operation, user) -> Operation:
    """The author sends a draft or rejected operation to their superior (D5, D7, D9)."""
    operation = _verrouiller(operation)
    if operation.statut not in MODIFIABLES:
        raise ValidationError(NON_SOUMISE)
    if operation.auteur_id != user.pk:
        raise PermissionDenied(AUTEUR_SEUL)
    if user.agent_id is None:
        raise ValidationError(circuit.SANS_AGENT)
    if not circuit.validateurs(user, timezone.localdate()):
        raise ValidationError(circuit.AUCUN_SUPERIEUR)
    _verifier(operation)
    raisons = [r for hook in approbations if (r := hook(operation))]
    _decider(operation, user, Decision.Etape.SOUMISSION, Decision.Resultat.SOUMISE)
    _changer(operation, user, S.SOUMISE, date_soumission=timezone.now(),
             approbation_requise=RegleApprobation.requise(operation.type_operation)
             or bool(raisons), motif_approbation=" ".join(raisons))  # fmt: skip
    return operation


@transaction.atomic
def valider(operation: Operation, user) -> Operation:
    """A superior validates; the directeur approves (D7, D10, D17)."""
    operation = _verrouiller(operation)
    _autoriser(operation, user)
    _verifier(operation)
    if operation.statut == S.A_APPROUVER:
        _decider(operation, user, Decision.Etape.APPROBATION, Decision.Resultat.APPROUVEE)
        _changer(operation, user, S.VALIDEE)
        return operation
    directeur = circuit.niveau_de(user, timezone.localdate()) == NiveauHierarchique.DIRECTEUR
    approuver_ensuite = operation.approbation_requise and not directeur
    _decider(operation, user, Decision.Etape.VALIDATION, Decision.Resultat.VALIDEE,
             approbation_incluse=operation.approbation_requise and directeur)  # fmt: skip
    _changer(operation, user, S.A_APPROUVER if approuver_ensuite else S.VALIDEE)
    return operation


@transaction.atomic
def rejeter(operation: Operation, user, motif: str) -> Operation:
    """A superior or the directeur sends the operation back with a reason (D7)."""
    operation = _verrouiller(operation)
    _autoriser(operation, user)
    motif = (motif or "").strip()
    if len(motif) < MOTIF_MIN:
        raise ValidationError({"motif": [MOTIF_TROP_COURT]})
    etape = (
        Decision.Etape.VALIDATION if operation.statut == S.SOUMISE else Decision.Etape.APPROBATION
    )
    _decider(operation, user, etape, Decision.Resultat.REJETEE, motif)
    _changer(operation, user, S.REJETEE)
    return operation
