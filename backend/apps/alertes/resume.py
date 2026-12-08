"""The daily email digest (notifications D8 to D14): after a successful run, each recipient
with an address and the preference on gets one email listing the alerts that run opened for
the types they receive."""

import logging
from collections import defaultdict
from dataclasses import dataclass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.prefetch import GenericPrefetch
from django.core.mail import EmailMultiAlternatives, mailers
from django.db.models import Exists, OuterRef, Q
from django.template.loader import render_to_string
from django.utils import timezone

from apps.agents.models import VALIDEE, Sortie
from apps.referentiels.models import TypeAlerte

from . import registre
from .models import Alerte, EnvoiResume, EtatAlerte, EtatExecution, ExecutionAlertes
from .serializers import AlerteSerializer

logger = logging.getLogger(__name__)


@dataclass
class Resume:
    utilisateur: object
    message: EmailMultiAlternatives


def en_mots(jours: int) -> str:
    if jours <= 0:
        return "aujourd'hui"
    if jours == 1:
        return "demain"
    return f"dans {jours} jours"


def sujet(total: int, execution: ExecutionAlertes) -> str:
    return f"SyRH — {total} nouvelle(s) alerte(s) du {execution.jour:%d/%m/%Y}"


def preparer(execution: ExecutionAlertes) -> list[Resume]:
    """The digests still to send for a run, in a fixed number of queries (D14): the run's
    open alerts, their types' groups, the recipients and their groups, and those already
    sent. Nothing for a run that did not succeed (D8)."""
    if execution.etat != EtatExecution.REUSSIE:
        return []
    alertes = list(
        Alerte.objects.filter(execution_ouverture=execution, etat=EtatAlerte.OUVERTE)
        .select_related("type", "agent", "stagiaire")
        .prefetch_related(GenericPrefetch("objet", registre.chargements()))
        .order_by("type__nom", "echeance", "-delai_jours", "id")
    )
    if not alertes:
        return []
    lignes = defaultdict(list)
    noms = {}
    for alerte, data in zip(alertes, AlerteSerializer(alertes, many=True).data, strict=True):
        lignes[alerte.type_id].append({
            **data,
            "echeance_fr": f"{alerte.echeance:%d/%m/%Y}",
            "quand": en_mots(data["jours_restants"]),
        })  # fmt: skip
        noms[alerte.type_id] = alerte.type.nom

    groupes_du_type = defaultdict(set)
    for type_id, groupe_id in TypeAlerte.groupes.through.objects.filter(
        typealerte_id__in=lignes
    ).values_list("typealerte_id", "group_id"):
        groupes_du_type[type_id].add(groupe_id)
    groupes = set().union(*groupes_du_type.values())

    User = get_user_model()
    sorti = Sortie.objects.filter(
        VALIDEE, agent_id=OuterRef("agent_id"), date_sortie__lt=timezone.localdate()
    )
    deja = EnvoiResume.objects.filter(execution=execution, utilisateur=OuterRef("pk"))
    destinataires = list(
        User.objects.filter(is_active=True, resume_quotidien=True)
        .exclude(email="")
        .filter(Q(groups__in=groupes) | Q(is_superuser=True))
        .exclude(Exists(sorti))
        .exclude(Exists(deja))
        .distinct()
        .order_by("pk")
    )
    groupes_de = defaultdict(set)
    for user_id, groupe_id in User.groups.through.objects.filter(
        user_id__in=[u.pk for u in destinataires], group_id__in=groupes
    ).values_list("user_id", "group_id"):
        groupes_de[user_id].add(groupe_id)

    lien = settings.SYRH_URL.rstrip("/") + "/alertes"
    resumes = []
    for user in destinataires:
        types = [
            t
            for t in sorted(lignes, key=lambda t: noms[t])
            if user.is_superuser or groupes_du_type[t] & groupes_de[user.pk]
        ]
        if not types:
            continue
        sections = [{"nom": noms[t], "alertes": lignes[t]} for t in types]
        total = sum(len(s["alertes"]) for s in sections)
        contexte = {
            "nom": user.first_name or user.username,
            "jour": execution.jour,
            "total": total,
            "sections": sections,
            "lien": lien,
        }
        message = EmailMultiAlternatives(
            subject=sujet(total, execution),
            body=render_to_string("alertes/resume.txt", contexte),
            to=[user.email],
        )
        message.attach_alternative(render_to_string("alertes/resume.html", contexte), "text/html")
        resumes.append(Resume(user, message))
    return resumes


def envoyer(execution: ExecutionAlertes) -> dict:
    """Send a run's digests (D8, D11). Each sent one is recorded so a retry skips it; a
    failed send is kept on the run (`erreurs_envoi`, the last try's) and the others still
    go. Never raises: the alerts are already saved, whatever happens here."""
    envoyes, erreurs = 0, []
    try:
        resumes = preparer(execution)
        if resumes:
            with mailers.default as mailer:
                for resume in resumes:
                    try:
                        mailer.send_messages([resume.message])
                    except Exception as error:  # noqa: BLE001 - one bad address stops no one
                        logger.exception("Résumé non envoyé à %s", resume.utilisateur)
                        erreurs.append(f"{resume.utilisateur.username} : {error}")
                        continue
                    EnvoiResume.objects.get_or_create(
                        execution=execution, utilisateur=resume.utilisateur
                    )
                    envoyes += 1
    except Exception as error:  # noqa: BLE001 - the mail server down, say
        logger.exception("Résumés du calcul %s non envoyés", execution.pk)
        erreurs.append(f"Envoi impossible : {error}")
    if erreurs or execution.erreurs_envoi:
        execution.erreurs_envoi = erreurs
        ExecutionAlertes.objects.filter(pk=execution.pk).update(erreurs_envoi=erreurs)
    return {"resumes_envoyes": envoyes, "erreurs_envoi": len(erreurs)}
