"""The agent's events under the validation workflow (validation workflow D12, D13, D17).

A new contract, assignment or classification opens an operation of its kind in
brouillon; a row that belongs to the hiring joins the Engagement's operation.
Before an operation moves on, each of its events must hold its mandatory pieces.
"""

from django.db.models import Model

from apps.validations.models import (
    CHANGEMENTS_CLASSEMENT,
    MODIFIABLES,
    Operation,
    TypeOperation,
)

from .evenements import evenement_de
from .models import Agent
from .pieces import etat_pieces

PIECES_MANQUANTES = "{evenement} : pièces obligatoires manquantes ({pieces})."


def ouvrir_engagement(agent: Agent, auteur) -> Operation:
    return Operation.objects.create(type_operation=TypeOperation.ENGAGEMENT, agent=agent,
                                    auteur=auteur, cree_par=auteur, modifie_par=auteur)  # fmt: skip


def _rattacher(row: Model, operation: Operation, auteur) -> None:
    row.operation = operation
    row.modifie_par = auteur
    row.save(update_fields=["operation"])


def ouvrir_operation(row: Model, auteur) -> Operation:
    """Attach a newly saved row to its operation (D13): a new one of its kind, or the
    Engagement's when the row belongs to the hiring and that operation can still change."""
    # Promotions D8: a classification change takes the kind its rules read.
    genre = getattr(row, "genre_changement", None)
    kind = (genre() if genre else None) or evenement_de(row).evenement
    if kind is None:
        premier = row.agent.contrats.select_related("operation").order_by("date_debut").first()
        engagement = premier.operation if premier else None
        if engagement is None or engagement.statut not in MODIFIABLES:
            engagement = ouvrir_engagement(row.agent, auteur)
        _rattacher(row, engagement, auteur)
        return engagement
    operation = Operation.objects.create(type_operation=kind, agent=row.agent, auteur=auteur,
                                         cree_par=auteur, modifie_par=auteur)  # fmt: skip
    _rattacher(row, operation, auteur)
    return operation


def ajuster_type(row: Model, auteur) -> None:
    """A corrected classification change keeps the type of its kind (promotions D8):
    a draft or rejected promotion that keeps its grade becomes an advancement, and the
    other way round."""
    operation = row.operation
    if operation is None or operation.type_operation not in CHANGEMENTS_CLASSEMENT:
        return
    genre = row.genre_changement()
    if genre and genre != operation.type_operation and operation.statut in MODIFIABLES:
        operation.type_operation = genre
        operation.modifie_par = auteur
        operation.save(update_fields=["type_operation"])


def lignes(operation: Operation) -> list[Model]:
    return [*operation.contrats.all(), *operation.affectations.all(), *operation.classements.all(),
            *operation.conjoints.all(), *operation.enfants.all(),
            *operation.fins_dependance.all(), *operation.interims.all(),
            *operation.suspensions.all(), *operation.reprises.all(),
            *operation.sorties.all(), *operation.sanctions.all(),
            *operation.distinctions.all(), *operation.absences.all()]  # fmt: skip


def verifier_pieces(operation: Operation) -> list[str]:
    """The French reasons an operation cannot move on: its events' missing pieces (D17)."""
    problemes = []
    for row in lignes(operation):
        etat = etat_pieces(row)
        manquantes = [p.nom for p in etat.pieces if p.obligatoire and not p.satisfaite]
        if manquantes:
            problemes.append(PIECES_MANQUANTES.format(
                evenement=etat.evenement.evenement_libelle, pieces=", ".join(manquantes)
            ))  # fmt: skip
    return problemes
