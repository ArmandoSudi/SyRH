"""The sessions and their participants (specs/2026-12-28-training-sessions). The only writer of
`Session` and `Inscription`."""

from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.models import Agent
from apps.agents.service import JoursDeService
from apps.referentiels.models import fr
from apps.validations import services
from apps.validations.models import (
    INSCRIPTIONS_FORMATION,
    Operation,
    StatutOperation,
    TypeOperation,
)
from apps.validations.serializers import nom_agent

from .models import ACTIVES, MOTIF_OBLIGATOIRE, SESSION_ANNULEE, Inscription, Session, net

VERROU = 0x53795248_0802  # pg_advisory_xact_lock key: "SyRH" + 8.2
AUCUN_AGENT = "Choisissez au moins un agent."
DEJA = "{agent} est déjà sur la liste."
AILLEURS = "{agent} suit déjà « {formation} » du {debut} au {fin}."
PAS_EN_SERVICE = "{agent} n'est pas en service le {jour}."
PLACES = "Il reste {n} place(s) sur {places}."
TROP_DE_PARTICIPANTS = "{n} agents sont déjà inscrits."
A_REJETER = "Cette inscription attend sa validation : c'est à votre supérieur de la rejeter."
DEJA_RETIREE = "Cette inscription ne compte déjà plus."
RESULTATS = "Des résultats sont enregistrés pour cette session : {suite}"
RIEN_A_VALIDER = "Aucune inscription de cette session n'attend votre validation."


def _verrouiller(session: Session) -> Session:
    """One writer at a time: an agent cannot be enrolled in two sessions at once."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    session = Session.objects.select_related("formation", "organisme").get(pk=session.pk)
    if session.annulee:
        raise ValidationError(SESSION_ANNULEE)
    return session


@transaction.atomic
def enregistrer(auteur, session: Session | None, **champs) -> Session:
    """A new session, or the correction of one: its new dates must suit its agents (D5)."""
    if session is None:
        session = Session(cree_par=auteur)
    else:
        session = _verrouiller(session)
    for nom, valeur in champs.items():
        setattr(session, nom, valeur)
    session.modifie_par = auteur
    session.full_clean()
    session.save()
    _verifier_resultats(session)
    inscrits = [i.agent for i in session.inscriptions.filter(ACTIVES).select_related("agent")]
    if session.places is not None and len(inscrits) > session.places:
        raise ValidationError({"places": [TROP_DE_PARTICIPANTS.format(n=len(inscrits))]})
    if erreurs := empechements(session, inscrits):
        raise ValidationError({"date_debut": erreurs})
    return session


def _verifier_resultats(session: Session) -> None:
    """A session with results stays over, and as long as what its agents followed (training
    results D6)."""
    saisies = session.inscriptions.exclude(presence="")
    if not saisies.exists():
        return
    if session.date_fin >= timezone.localdate():
        raise ValidationError({"date_fin": [RESULTATS.format(suite="elle doit rester terminée.")]})
    suivies = saisies.aggregate(m=Max("heures_suivies"))["m"]
    if suivies is not None and session.heures <= suivies:
        suite = f"un agent en a suivi {suivies} heures sans la finir."
        raise ValidationError({"heures": [RESULTATS.format(suite=suite)]})


def empechements(session: Session, agents: list[Agent]) -> list[str]:
    """Why some of the agents cannot follow the session, by name (D7)."""
    if not agents:
        return []
    ids = [a.pk for a in agents]
    service = JoursDeService(session.date_debut, session.date_fin, ids)
    ailleurs = {
        i.agent_id: i.session
        for i in Inscription.objects.filter(
            ACTIVES, agent__in=ids, session__date_annulation__isnull=True,
            session__date_debut__lte=session.date_fin, session__date_fin__gte=session.date_debut,
        )
        .exclude(session=session)
        .select_related("session__formation")
    }  # fmt: skip
    erreurs = []
    for agent in agents:
        nom = nom_agent(agent)
        absent = next(
            (
                jour
                for jour in (session.date_debut, session.date_fin)
                if not service.en_service(agent.pk, jour)
            ),
            None,
        )
        if absent:
            erreurs.append(PAS_EN_SERVICE.format(agent=nom, jour=fr(absent)))
        elif autre := ailleurs.get(agent.pk):
            erreurs.append(AILLEURS.format(
                agent=nom, formation=autre.formation.intitule, debut=fr(autre.date_debut),
                fin=fr(autre.date_fin),
            ))  # fmt: skip
    return erreurs


@transaction.atomic
def inscrire(session: Session, agents: Iterable[Agent], auteur) -> list[Inscription]:
    """Enrols them all, or none, and submits each to the author's superior (D6, D7)."""
    session = _verrouiller(session)
    agents = list({a.pk: a for a in agents}.values())
    if not agents:
        raise ValidationError({"agents": [AUCUN_AGENT]})
    inscrits = set(session.inscriptions.filter(ACTIVES).values_list("agent_id", flat=True))
    erreurs = [DEJA.format(agent=nom_agent(a)) for a in agents if a.pk in inscrits]
    erreurs += empechements(session, [a for a in agents if a.pk not in inscrits])
    if session.places is not None and len(inscrits) + len(agents) > session.places:
        libres = max(0, session.places - len(inscrits))
        erreurs.append(PLACES.format(n=libres, places=session.places))
    if erreurs:
        raise ValidationError({"agents": erreurs})
    faites = []
    for agent in agents:
        operation = Operation.objects.create(
            type_operation=TypeOperation.INSCRIPTION_FORMATION, agent=agent, auteur=auteur,
            cree_par=auteur, modifie_par=auteur,
        )  # fmt: skip
        inscription = Inscription.objects.create(
            session=session, agent=agent, operation=operation, cree_par=auteur, modifie_par=auteur
        )
        inscription.operation = services.soumettre(operation, auteur)
        faites.append(inscription)
    return faites


@transaction.atomic
def valider(session: Session, user) -> int:
    """Validates every enrolment waiting for this user; how many (D6)."""
    n = 0
    attente = session.inscriptions.filter(operation__statut=StatutOperation.SOUMISE)
    for inscription in attente.select_related("operation__auteur"):
        if services.peut_decider(inscription.operation, user):
            services.valider(inscription.operation, user)
            n += 1
    if not n:
        raise ValidationError(RIEN_A_VALIDER)
    return n


@transaction.atomic
def retirer(inscription: Inscription, motif: str, auteur) -> Inscription:
    """A validated enrolment that no longer counts (D9)."""
    _verrouiller(inscription.session)
    inscription = Inscription.objects.select_related("operation").get(pk=inscription.pk)
    if not inscription.active:
        raise ValidationError(DEJA_RETIREE)
    if not inscription.validee:
        raise ValidationError(A_REJETER)
    if inscription.presence:
        raise ValidationError(RESULTATS.format(suite="marquez plutôt l'agent absent."))
    inscription.motif_retrait = _motif(motif)
    inscription.date_retrait = timezone.now()
    inscription.retire_par = inscription.modifie_par = auteur
    inscription.save()
    return inscription


@transaction.atomic
def annuler(session: Session, motif: str, auteur) -> Session:
    """The session does not take place (D5)."""
    session = _verrouiller(session)
    if session.inscriptions.exclude(presence="").exists():
        raise ValidationError(RESULTATS.format(suite="elle a eu lieu."))
    session.motif_annulation = _motif(motif)
    session.date_annulation = timezone.now()
    session.modifie_par = auteur
    session.save()
    return session


def _motif(motif: str) -> str:
    motif = net(motif)
    if not motif:
        raise ValidationError({"motif": [MOTIF_OBLIGATOIRE]})
    return motif


def verifier_inscription(operation: Operation) -> list[str]:
    """Before each submission and validation: a cancelled session takes nobody."""
    if operation.type_operation not in INSCRIPTIONS_FORMATION:
        return []
    inscription = Inscription.objects.filter(operation=operation).select_related("session").first()
    return [SESSION_ANNULEE] if inscription and inscription.session.annulee else []


def pour_validations(operations) -> dict[int, dict]:
    """By operation, the session « Validations » shows."""
    return {
        op.pk: {
            "session": s.pk,
            "formation": s.formation.intitule,
            "organisme": s.organisme.nom,
            "lieu": lieu(s),
            "date_debut": s.date_debut,
            "date_fin": s.date_fin,
        }
        for op in operations
        if op.type_operation in INSCRIPTIONS_FORMATION
        for s in [op.inscription_formation.session]
    }


def lieu(session: Session) -> str:
    return "À distance" if session.a_distance else f"{session.ville}, {session.pays}"
