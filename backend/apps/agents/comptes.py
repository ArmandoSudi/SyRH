"""Entering an agent's bank account: submitted to the author's superior at once, corrected or
withdrawn while it is rejected (bank transfer D1 to D5, specs/2026-12-16-bank-transfer). A validated
account never changes: the next one takes over from its date."""

from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.validations import services
from apps.validations.models import EN_COURS, Operation, StatutOperation, TypeOperation

from .models import COMPTE_RETIRE, Agent, CompteBancaire

SAISIE_OUVERTE = {
    True: "Un compte de cet agent attend déjà sa validation.",
    False: "Un compte de cet agent a été rejeté : corrigez-le ou retirez-le.",
}
PAS_REJETE = "Seule une saisie rejetée se corrige ou se retire."
CHAMPS = ("banque", "numero", "date_effet")


def ouverte(agent: Agent) -> CompteBancaire | None:
    """The entry that waits or is rejected, at most one per agent (D5)."""
    return (
        CompteBancaire.objects.filter(agent=agent, retire=False, operation__isnull=False)
        .exclude(operation__statut=StatutOperation.VALIDEE)
        .select_related("operation")
        .first()
    )


def _enregistrer(compte: CompteBancaire, donnees: dict, auteur) -> None:
    for champ in CHAMPS:
        if champ in donnees:
            setattr(compte, champ, donnees[champ])
    compte.modifie_par = auteur
    compte.full_clean()
    compte.save()


@transaction.atomic
def saisir(agent: Agent, donnees: dict, auteur) -> CompteBancaire:
    agent = Agent.objects.select_for_update().get(pk=agent.pk)  # one entry at a time
    if (autre := ouverte(agent)) is not None:
        raise ValidationError({"agent": [SAISIE_OUVERTE[autre.operation.statut in EN_COURS]]})
    qui = {"cree_par": auteur, "modifie_par": auteur}
    operation = Operation.objects.create(
        type_operation=TypeOperation.COMPTE_BANCAIRE, agent=agent, auteur=auteur, **qui
    )
    compte = CompteBancaire(agent=agent, operation=operation, cree_par=auteur)
    _enregistrer(compte, donnees, auteur)
    compte.operation = services.soumettre(operation, auteur)
    return compte


def _rejete(compte: CompteBancaire) -> CompteBancaire:
    """The row under the lock of its operation, when it is still a rejected entry."""
    if compte.operation_id is None:
        raise ValidationError(PAS_REJETE)
    operation = Operation.objects.select_for_update().get(pk=compte.operation_id)
    compte = CompteBancaire.objects.select_for_update().get(pk=compte.pk)
    compte.operation = operation
    if compte.retire or operation.statut != StatutOperation.REJETEE:
        raise ValidationError(PAS_REJETE)
    return compte


@transaction.atomic
def corriger(compte: CompteBancaire, donnees: dict, auteur) -> CompteBancaire:
    """Correct a rejected entry and submit it again. Whoever corrects it becomes its author: they
    answer for the number, and cannot validate it (D4)."""
    compte = _rejete(compte)
    _enregistrer(compte, donnees, auteur)
    operation = compte.operation
    if operation.auteur_id != auteur.pk:
        operation.auteur = operation.modifie_par = auteur
        operation.save(update_fields=["auteur"])
    compte.operation = services.soumettre(operation, auteur)
    return compte


@transaction.atomic
def retirer(compte: CompteBancaire, auteur) -> None:
    compte = _rejete(compte)
    compte.retire = True
    compte.modifie_par = auteur
    compte.save(update_fields=["retire"])


def verifier_compte(operation: Operation) -> list[str]:
    if operation.type_operation != TypeOperation.COMPTE_BANCAIRE:
        return []
    return [COMPTE_RETIRE] if operation.compte_bancaire.retire else []


def decrire(compte: CompteBancaire) -> dict:
    """What « Validations » shows of an account, to whoever opens Paie (D7)."""
    return {
        "banque_code": compte.banque.code,
        "banque_nom": compte.banque.nom,
        "numero": compte.numero,
        "date_effet": compte.date_effet,
    }


def pour_validations(operations: Iterable[Operation]) -> dict[int, dict]:
    """By operation, the account entered and the one it replaces, in one query."""
    saisis = [
        op.compte_bancaire
        for op in operations
        if op.type_operation == TypeOperation.COMPTE_BANCAIRE
    ]
    agents = Agent.objects.prefetch_related(
        "comptes_bancaires__banque", "comptes_bancaires__operation"
    ).in_bulk({compte.agent_id for compte in saisis})
    resultat = {}
    for compte in saisis:
        actuel = agents[compte.agent_id].compte_bancaire_au(compte.date_effet)
        if actuel is not None and actuel.pk == compte.pk:  # validated since
            actuel = None
        resultat[compte.operation_id] = {
            **decrire(compte),
            "remplace": decrire(actuel) if actuel else None,
        }
    return resultat
