"""What came of a session: attendance, results and certificates
(specs/2026-12-28-training-results). The only writer of these fields of `Inscription`."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.agents.documents import deposer_une_fois
from apps.agents.models import Agent
from apps.referentiels.models import Evenement, PieceRequise, TypeDocument
from apps.validations.serializers import nom_agent

from .models import VALIDEES, Inscription, Presence, Session, net
from .sessions import _verrouiller

PAS_FINIE = "La session n'est pas terminée."
RIEN = "Aucun résultat à enregistrer."
INCONNUE = "Une des inscriptions n'est plus validée : rechargez la page."
PRESENCE_REQUISE = "Indiquez la présence de {agent}."
HEURES = "{agent} : indiquez entre 1 et {max} heures suivies."
RESULTAT_REQUIS = "Indiquez le résultat de {agent}."
A_UN_CERTIFICAT = "{agent} a un certificat : l'agent était présent."
CERTIFICAT_SANS_PRESENCE = "Enregistrez d'abord la présence de l'agent."
CERTIFICAT_ABSENT = "Un agent absent n'a pas de certificat."
SANS_TYPE = (
    "Aucun type de pièce n'est prévu pour l'événement « Formation » : demandez-le à un "
    "gestionnaire des référentiels."
)
TYPE_INCONNU = "Choisissez un type de pièce prévu pour l'événement « Formation »."
FICHIER_REQUIS = "Choisissez le fichier du certificat."
REMPLACE = "Remplacé par un autre certificat."


@transaction.atomic
def enregistrer(session: Session, lignes: list[dict], auteur) -> None:
    """The attendance and result of several agents, all or none (D1 to D4). Each line has `id`,
    `presence`, `heures_suivies` and `resultat`."""
    session = _verrouiller(session)
    if session.date_fin >= timezone.localdate():
        raise ValidationError(PAS_FINIE)
    if not lignes:
        raise ValidationError(RIEN)
    inscriptions = {
        i.pk: i for i in session.inscriptions.filter(VALIDEES).select_related("agent", "certificat")
    }
    if any(ligne["id"] not in inscriptions for ligne in lignes):
        raise ValidationError(INCONNUE)
    erreurs, changees = [], []
    for ligne in lignes:
        inscription = inscriptions[ligne["id"]]
        inscription.presence = ligne["presence"]
        partiel = inscription.presence == Presence.PARTIEL
        inscription.heures_suivies = ligne.get("heures_suivies") if partiel else None
        absent = inscription.presence == Presence.ABSENT
        inscription.resultat = "" if absent else ligne.get("resultat", "")
        if erreur := _erreur(inscription, session):
            erreurs.append(
                erreur.format(agent=nom_agent(inscription.agent), max=session.heures - 1)
            )
        changees.append(inscription)
    if erreurs:
        raise ValidationError({"lignes": erreurs})
    for inscription in changees:
        inscription.modifie_par = auteur
        inscription.save()


def _erreur(inscription: Inscription, session: Session) -> str | None:
    if not inscription.presence:
        return PRESENCE_REQUISE
    if inscription.presence == Presence.ABSENT:
        return A_UN_CERTIFICAT if certificat(inscription) else None
    if inscription.presence == Presence.PARTIEL and not (
        1 <= (inscription.heures_suivies or 0) < session.heures
    ):
        return HEURES
    return None if inscription.resultat else RESULTAT_REQUIS


def certificat(inscription: Inscription):
    """Its certificate, unless retired from the agent's documents since."""
    document = inscription.certificat
    return document if document is not None and not document.retire else None


def types_certificat() -> list[TypeDocument]:
    """The types of document « Formation » asks for today (D5)."""
    jour = timezone.localdate()
    exigences = PieceRequise.objects.ouvertes(jour).filter(evenement=Evenement.FORMATION)
    return list(
        TypeDocument.objects.ouvertes(jour)
        .filter(pk__in=exigences.values("type_document"))
        .order_by("nom")
    )


def joindre(inscription: Inscription, auteur, *, intitule="", fichier=None, type_document=None):
    """The certificate of an agent: its title, its file, or both (D5)."""
    depose = None
    try:
        with transaction.atomic():
            _verrouiller(inscription.session)
            inscription = Inscription.objects.select_related(
                "agent", "certificat", "operation", "session"
            ).get(pk=inscription.pk)
            if not inscription.validee or not inscription.presence:
                raise ValidationError(CERTIFICAT_SANS_PRESENCE)
            if inscription.presence == Presence.ABSENT:
                raise ValidationError(CERTIFICAT_ABSENT)
            ancien = certificat(inscription)
            if fichier is None and ancien is None:
                raise ValidationError({"fichier": [FICHIER_REQUIS]})
            if fichier is not None:
                document, nouveau = deposer_une_fois(
                    inscription.agent, _type(type_document), fichier, None, auteur
                )
                depose = document if nouveau else None
                inscription.certificat = document
            inscription.certificat_intitule = net(intitule)
            inscription.modifie_par = auteur
            inscription.save()
            if ancien is not None and ancien != inscription.certificat:
                ailleurs = Inscription.objects.filter(certificat=ancien)
                if not ailleurs.exists():
                    ancien.retirer(REMPLACE, auteur)
    except BaseException:
        if depose is not None:  # no row, so no file
            depose.fichier.storage.delete(depose.fichier.name)
        raise


def _type(choisi: int | None) -> TypeDocument:
    types = types_certificat()
    if not types:
        raise ValidationError({"fichier": [SANS_TYPE]})
    if choisi is None and len(types) == 1:
        return types[0]
    for type_document in types:
        if type_document.pk == choisi:
            return type_document
    raise ValidationError({"type_document": [TYPE_INCONNU]})


def de_l_agent(agent: Agent):
    """The trainings of an agent's record, newest first (D7)."""
    return (
        Inscription.objects.filter(VALIDEES, agent=agent, session__date_annulation__isnull=True)
        .select_related(
            "session__formation", "session__organisme", "certificat__type_document"
        )
        .order_by("-session__date_debut", "-pk")
    )  # fmt: skip


def acquis(inscriptions) -> list[str]:
    """The skills given by those followed and not failed, each once (D8)."""
    lues = [i.session.formation.competences for i in inscriptions if i.acquise]
    return list(dict.fromkeys(c for c in lues if c))
