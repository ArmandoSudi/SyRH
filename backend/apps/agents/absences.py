"""Recording, cancelling and shortening absences (absences D4, D9, D11, D13 to D15).

A type with validation opens its Absence operation in brouillon; the piece is checked when
it is submitted, like every event's (validation D17). A type without validation checks
every rule, piece included, and stores the absence validated, with no operation. A
validated absence is cancelled with a reason or shortened to its actual end, outside the
circuit; both are audited.
"""

from datetime import date, timedelta

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.referentiels.models import fr

from .models import Absence, Agent, Document, PieceJointe, StatutAbsence
from .validation import ouvrir_operation

PIECE_REQUISE = "Le type « {type} » exige la pièce « {piece} » : joignez-la."
PIECE_AUTRE_AGENT = "Cette pièce n'existe pas dans le dossier de l'agent."
PAS_VALIDEE_ANNULER = "Seule une absence validée s'annule."
PAS_VALIDEE_RACCOURCIR = "Seule une absence validée se raccourcit."
MOTIF_ANNULATION_REQUIS = "Indiquez le motif de l'annulation."
PAS_VALIDEE_NAISSANCE = (
    "La date de naissance s'ajoute ici une fois le congé validé ; avant, corrigez l'absence."
)
FIN_REELLE_REQUISE = "Indiquez le dernier jour d'absence effectif."
FIN_REELLE_HORS = (
    "Le dernier jour effectif se place entre le {debut} et le {veille}, veille du dernier jour "
    "actuel."
)


def _documents(agent: Agent, ids: list[int]) -> list[Document]:
    documents = list(Document.objects.filter(agent=agent, pk__in=ids).select_related(
        "type_document"))  # fmt: skip
    if len(documents) != len(set(ids)):
        raise ValidationError({"documents": [PIECE_AUTRE_AGENT]})
    return documents


def _joindre(row: Absence, documents: list[Document], auteur) -> None:
    content_type = ContentType.objects.get_for_model(Absence)
    for document in documents:
        lien = PieceJointe(document=document, content_type=content_type, objet_id=row.pk,
                           cree_par=auteur, modifie_par=auteur)  # fmt: skip
        lien.full_clean()
        lien.save()


def check_piece(row: Absence, documents: list[Document]) -> None:
    """D4, D11: a type that asks for a piece needs a document of that type, not retired."""
    code = row.piece_exigee
    if code and not any(d.type_document.code == code and not d.retire for d in documents):
        raise ValidationError({"documents": [PIECE_REQUISE.format(
            type=row.type.nom, piece=row.type.type_document.nom)]})  # fmt: skip


@transaction.atomic
def enregistrer(agent: Agent, data: dict, documents: list[int], auteur) -> Absence:
    """A new absence with its pieces: a draft in the circuit, or validated at once when
    its type goes without validation (D11)."""
    row = Absence(agent=agent, cree_par=auteur, modifie_par=auteur, **data)
    pieces = _documents(agent, documents)
    row.full_clean()
    if not row.type.avec_validation:
        check_piece(row, pieces)
    row.save()
    if row.type.avec_validation:
        ouvrir_operation(row, auteur)
    _joindre(row, pieces, auteur)
    return row


def _verrouiller(row: Absence) -> Absence:
    return (
        Absence.objects.select_for_update(of=("self",))
        .select_related("operation", "type", "agent")
        .get(pk=row.pk)
    )


@transaction.atomic
def annuler(row: Absence, motif: str, auteur) -> Absence:
    """D13: a validated absence is cancelled with a reason; it frees its days."""
    row = _verrouiller(row)
    if row.statut != StatutAbsence.VALIDEE:
        raise ValidationError({"non_field_errors": [PAS_VALIDEE_ANNULER]})
    motif = (motif or "").strip()
    if not motif:
        raise ValidationError({"motif_annulation": [MOTIF_ANNULATION_REQUIS]})
    row.date_annulation = timezone.now()
    row.motif_annulation = motif
    row.annule_par = auteur
    row.modifie_par = auteur
    row.save(update_fields=["date_annulation", "motif_annulation", "annule_par"])
    return row


@transaction.atomic
def raccourcir(row: Absence, jour: date | None, auteur) -> Absence:
    """D14: an early return; the planned dates stay, the actual end moves earlier."""
    row = _verrouiller(row)
    if row.statut != StatutAbsence.VALIDEE:
        raise ValidationError({"non_field_errors": [PAS_VALIDEE_RACCOURCIR]})
    if jour is None:
        raise ValidationError({"date_fin_reelle": [FIN_REELLE_REQUISE]})
    fin = row.fin_effective
    if not (row.date_debut <= jour < fin):
        raise ValidationError({"date_fin_reelle": [FIN_REELLE_HORS.format(
            debut=fr(row.date_debut), veille=fr(fin - timedelta(days=1)))]})  # fmt: skip
    row.date_fin_reelle = jour
    row.modifie_par = auteur
    row.save(update_fields=["date_fin_reelle"])
    return row


@transaction.atomic
def enregistrer_naissance(row: Absence, jour: date | None, auteur) -> Absence:
    """Maternity and sickness D5: the actual birth date of a validated maternity leave,
    recorded, corrected or emptied; the leave keeps its dates."""
    row = _verrouiller(row)
    if row.statut != StatutAbsence.VALIDEE:
        raise ValidationError({"non_field_errors": [PAS_VALIDEE_NAISSANCE]})
    row.naissance = jour
    errors: dict[str, list[str]] = {}
    row.check_naissance(errors)
    if errors.get("naissance"):
        raise ValidationError({"naissance": errors["naissance"]})
    row.modifie_par = auteur
    row.save(update_fields=["naissance"])
    return row
