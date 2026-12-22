"""The payslips of an approved month, emailed to the agents (payslips by email D6 to D13, D16, D17,
specs/2026-12-18-payslips-by-email).

`lancer()` records a sending and queues it; the worker's `executer()` sends what was not sent
yet, through one connection, and records the outcome of each payslip. No address ever leaves
this module: the report gives the outcomes only (D13, principle 9).
"""

import logging
import smtplib
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage, mailers
from django.db import transaction
from django.utils import timezone

from apps.agents.models import VALIDEE, Coordonnees, Sortie
from apps.core.messagerie import raison
from apps.validations.models import StatutOperation

from .bulletin_pdf import mois_bilingue
from .double_paie import refus_de_payer
from .impression import un_par_un
from .models import (
    BulletinPaie,
    CloturePaie,
    EnvoiBulletin,
    IssueEnvoi,
    LotEnvoi,
    PeriodePaie,
    StatutLot,
)

logger = logging.getLogger(__name__)

PAS_APPROUVE = "Les bulletins partent par courriel une fois la clôture du mois approuvée."
DEJA_EN_COURS = "Les bulletins de ce mois sont déjà en cours d'envoi."
RIEN_A_ENVOYER = "Tous les bulletins de ce mois sont déjà envoyés."
INTERROMPU = "Envoi interrompu : le service d'envoi s'est arrêté avant la fin."
# A sending still « en cours » after this was cut short (the worker stopped): it blocks nothing.
OUBLI = timedelta(hours=2)
# Outcomes are written by groups, so the report moves while the month is sent.
PAQUET = 25

SUJET = "Bulletin de paie — {mois}"
TEXTE = """Bonjour {nom},

Veuillez trouver ci-joint votre bulletin de paie de {mois}.

Ce message est envoyé par SyRH, le système de gestion des ressources humaines de l'ARPTC.
Ne répondez pas à cette adresse : pour toute question sur votre paie, adressez-vous au
service Rémunération.

Autorité de Régulation de la Poste et des Télécommunications du Congo
"""

# The errors of one message only: the others still go (D11).
D_UN_MESSAGE = (
    smtplib.SMTPRecipientsRefused,
    smtplib.SMTPSenderRefused,
    smtplib.SMTPDataError,
    smtplib.SMTPNotSupportedError,
    UnicodeError,
    ValueError,
)


def cloture_envoyable(periode: PeriodePaie) -> CloturePaie:
    """The approved closing whose payslips leave (D6), or why they cannot."""
    cloture = periode.cloture
    if (
        cloture is None
        or cloture.operation.statut != StatutOperation.VALIDEE
        or not cloture.fait_foi
    ):
        raise ValidationError({"mois": [PAS_APPROUVE]})
    if motif := refus_de_payer(periode.mois):  # parallel run D4
        raise ValidationError({"mois": [motif]})
    return cloture


def _actifs(periode: PeriodePaie):
    return LotEnvoi.objects.filter(periode=periode).exclude(statut=StatutLot.TERMINE)


@transaction.atomic
def lancer(periode: PeriodePaie, auteur) -> LotEnvoi:
    """Record a sending of the month and queue it for the worker (D6, D9, D11). It sends what
    was not sent yet: the first time everything, then the failures and the new addresses."""
    from .tasks import envoyer_bulletins

    periode = PeriodePaie.objects.select_for_update().get(pk=periode.pk)
    cloture = cloture_envoyable(periode)
    for lot in _actifs(periode).select_for_update():
        if lot.date_creation > timezone.now() - OUBLI:
            raise ValidationError({"mois": [DEJA_EN_COURS]})
        lot.statut, lot.fin, lot.erreur = StatutLot.TERMINE, timezone.now(), INTERROMPU
        lot.save(update_fields=["statut", "fin", "erreur"])
    if not cloture.bulletins.exclude(envoi__issue=IssueEnvoi.ENVOYE).exists():
        raise ValidationError({"mois": [RIEN_A_ENVOYER]})
    lot = LotEnvoi.objects.create(periode=periode, cree_par=auteur, modifie_par=auteur)
    transaction.on_commit(lambda: envoyer_bulletins.enqueue(lot.pk))
    return lot


def _message(bulletin: BulletinPaie, adresse: str, fichier, mois: str) -> EmailMessage:
    """No amount in the text: it is in the PDF (D7)."""
    message = EmailMessage(
        SUJET.format(mois=mois), TEXTE.format(nom=bulletin.nom, mois=mois), to=[adresse]
    )
    message.attach(fichier.nom, fichier.contenu, "application/pdf")
    return message


class _Issues:
    """The outcomes of a sending, written by groups of PAQUET (D10)."""

    def __init__(self, lot: LotEnvoi, tentatives: dict[int, int]):
        self.lot, self.tentatives = lot, tentatives
        self.attente: list[EnvoiBulletin] = []
        self.comptes = dict.fromkeys(IssueEnvoi.values, 0)

    def noter(self, bulletin: BulletinPaie, issue: str, erreur: str = "") -> None:
        maintenant = timezone.now()
        self.comptes[issue] += 1
        self.attente.append(
            EnvoiBulletin(
                bulletin=bulletin,
                lot=self.lot,
                issue=issue,
                le=maintenant,
                erreur=erreur[:2000],
                tentatives=self.tentatives.get(bulletin.pk, 0) + 1,
                cree_par_id=self.lot.cree_par_id,
                modifie_par_id=self.lot.cree_par_id,
            )
        )
        if len(self.attente) >= PAQUET:
            self.ecrire()

    def ecrire(self) -> None:
        # In bulk, without an audit entry each: the sending is in the log with its counts (D16).
        if self.attente:
            EnvoiBulletin.objects.bulk_create(
                self.attente,
                update_conflicts=True,
                unique_fields=["bulletin"],
                update_fields=[
                    "lot",
                    "issue",
                    "le",
                    "erreur",
                    "tentatives",
                    "date_modification",
                    "modifie_par",
                ],  # fmt: skip
            )
            self.attente = []


def executer(lot_id: int) -> dict:
    """Send what the month has not sent yet (D7 to D11). Never raises for a mail problem: each
    failure is an outcome, and a server that cannot be reached fails what is left."""
    lot = LotEnvoi.objects.select_related("periode").get(pk=lot_id)
    if lot.statut != StatutLot.EN_ATTENTE:
        return {"lot": lot.pk, "statut": lot.statut}
    lot.statut, lot.debut = StatutLot.EN_COURS, timezone.now()
    lot.save(update_fields=["statut", "debut"])
    try:
        issues = _envoyer(lot)
    except Exception as error:
        logger.exception("Envoi des bulletins %s interrompu", lot.pk)
        lot.erreur = raison(error)
        issues = None
        raise
    finally:
        if issues is not None:
            issues.ecrire()
            c = issues.comptes
            lot.envoyes, lot.sans_adresse = c[IssueEnvoi.ENVOYE], c[IssueEnvoi.SANS_ADRESSE]
            lot.decedes, lot.echecs = c[IssueEnvoi.DECEDE], c[IssueEnvoi.ECHEC]
        lot.statut, lot.fin = StatutLot.TERMINE, timezone.now()
        lot.save()
    return {"lot": lot.pk, "envoyes": lot.envoyes, "echecs": lot.echecs}


def _envoyer(lot: LotEnvoi) -> _Issues:
    periode = lot.periode
    cloture = cloture_envoyable(periode)
    bulletins = list(
        cloture.bulletins.exclude(envoi__issue=IssueEnvoi.ENVOYE)
        .defer("detail")
        .order_by("unite_nom", "nom", "matricule")
        .prefetch_related("lignes__rubrique")
    )
    agents = [b.agent_id for b in bulletins]
    tentatives = dict(
        EnvoiBulletin.objects.filter(bulletin__in=bulletins).values_list(
            "bulletin_id", "tentatives"
        )
    )
    adresses = dict(
        Coordonnees.objects.filter(agent_id__in=agents)
        .exclude(courriel="")
        .values_list("agent_id", "courriel")
    )
    decedes = set(
        Sortie.objects.filter(VALIDEE, agent_id__in=agents, motif__deces=True).values_list(
            "agent_id", flat=True
        )
    )
    issues = _Issues(lot, tentatives)
    a_envoyer = []
    for b in bulletins:
        if b.agent_id in decedes:
            issues.noter(b, IssueEnvoi.DECEDE)  # the payslip goes to the heirs (D8)
        elif b.agent_id not in adresses:
            issues.noter(b, IssueEnvoi.SANS_ADRESSE)
        else:
            a_envoyer.append(b)
    if not a_envoyer:
        return issues

    mois = mois_bilingue(periode.mois)[0]
    arret = ""
    try:
        mailer = mailers.default
        mailer.open()
    except Exception as error:  # noqa: BLE001 - the server's answer is the outcome
        arret, mailer = raison(error), None
    try:
        fichiers = un_par_un(periode, a_envoyer)
        for b in a_envoyer:
            if arret:
                issues.noter(b, IssueEnvoi.ECHEC, arret)
                continue
            message = _message(b, adresses[b.agent_id], next(fichiers), mois)
            try:
                mailer.send_messages([message])
            except D_UN_MESSAGE as error:
                issues.noter(b, IssueEnvoi.ECHEC, raison(error))
                continue
            except Exception as error:  # noqa: BLE001 - the connection is lost: try once more
                issues.noter(b, IssueEnvoi.ECHEC, raison(error))
                mailer.close()
                try:
                    mailer.open()
                except Exception as perdu:  # noqa: BLE001
                    arret = raison(perdu)
                continue
            issues.noter(b, IssueEnvoi.ENVOYE)
    finally:
        if mailer is not None:
            try:
                mailer.close()
            except Exception:  # noqa: BLE001 - closing a dead connection
                pass
    return issues


def rapport(periode: PeriodePaie) -> dict:
    """The outcomes of the month's payslips, never an address (D13), in a fixed number of
    queries (D17); and what a sending would do now, for its confirmation (D6)."""
    try:
        cloture = cloture_envoyable(periode)
    except ValidationError as error:
        return {"envoyable": False, "blocage": error.message_dict["mois"][0]}
    bulletins = list(
        cloture.bulletins.select_related("envoi")
        .only(
            "id",
            "agent_id",
            "matricule",
            "nom",
            "unite_nom",
            "envoi__issue",
            "envoi__le",
            "envoi__erreur",
            "envoi__tentatives",
        )  # fmt: skip
        .order_by("unite_nom", "nom", "matricule")
    )
    agents = [b.agent_id for b in bulletins]
    avec_adresse = set(
        Coordonnees.objects.filter(agent_id__in=agents)
        .exclude(courriel="")
        .values_list("agent_id", flat=True)
    )
    decedes = set(
        Sortie.objects.filter(VALIDEE, agent_id__in=agents, motif__deces=True).values_list(
            "agent_id", flat=True
        )
    )
    lot = LotEnvoi.objects.filter(periode=periode).select_related("cree_par__agent").first()
    totaux = dict.fromkeys(["a_envoyer", *IssueEnvoi.values], 0)
    previsions = {"partiront": 0, "sans_adresse": 0, "decedes": 0}
    lignes = []
    for b in bulletins:
        envoi = getattr(b, "envoi", None)
        issue = envoi.issue if envoi else None
        totaux[issue or "a_envoyer"] += 1
        if issue != IssueEnvoi.ENVOYE:
            if b.agent_id in decedes:
                previsions["decedes"] += 1
            elif b.agent_id in avec_adresse:
                previsions["partiront"] += 1
            else:
                previsions["sans_adresse"] += 1
        lignes.append(
            {
                "bulletin": b.pk,
                "matricule": b.matricule,
                "nom": b.nom,
                "unite": b.unite_nom,
                "issue": issue,
                "issue_libelle": IssueEnvoi(issue).label if issue else "À envoyer",
                "le": envoi.le if envoi else None,
                "erreur": envoi.erreur if envoi else "",
                "tentatives": envoi.tentatives if envoi else 0,
            }
        )
    return {
        "envoyable": True,
        "blocage": "",
        "en_cours": lot is not None and lot.statut != StatutLot.TERMINE,
        "lot": _lot(lot),
        "totaux": totaux,
        "previsions": previsions,
        "agents": lignes,
    }


def _lot(lot: LotEnvoi | None) -> dict | None:
    if lot is None:
        return None
    from apps.validations.serializers import nom_utilisateur

    return {
        "statut": lot.statut,
        "statut_libelle": lot.get_statut_display(),
        "lance_par": nom_utilisateur(lot.cree_par),
        "lance_le": lot.date_creation,
        "debut": lot.debut,
        "fin": lot.fin,
        "envoyes": lot.envoyes,
        "sans_adresse": lot.sans_adresse,
        "decedes": lot.decedes,
        "echecs": lot.echecs,
        "erreur": lot.erreur,
    }
