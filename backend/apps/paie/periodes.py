"""The months of pay: opening, starting, submitting for closing, and the lock later phases use
(pay period D3 to D9, specs/2026-12-15-pay-period).

A month is closed when its closing's operation is validated, so nothing here closes one: the
circuit does. Refusals are French ValidationErrors, keyed by field when there is one.
"""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from apps.agents.jours_paie import mois_suivant
from apps.agents.releves import du_mois
from apps.referentiels.models import ParametreManquant
from apps.validations import services
from apps.validations.models import EN_COURS, Operation, StatutOperation, TypeOperation

from . import bulletins, controle, decomptes, prets
from .models import (
    PERIODE_CLOTUREE,
    PERIODE_EXISTE,
    PERIODE_PREMIER_JOUR,
    CloturePaie,
    EtatPeriode,
    PeriodePaie,
    VersementScolarite,
)
from .variables import Source, mois_transmis, source

VERROU = 0x53795248_0603  # pg_advisory_xact_lock key: "SyRH" + 6.3

MOIS_SUIVANT = "Le prochain mois à ouvrir est celui {mois}."
DEJA_OUVERTE = "Le mois {mois} est déjà ouvert et son traitement n'a pas démarré."
DEJA_DEMARREE = "Le traitement de ce mois a déjà démarré."
PRECEDENT_NON_CLOS = "Le mois {mois} doit d'abord être clôturé."
NON_DEMARREE = "Le traitement de ce mois n'a pas démarré."
SANS_RELEVE = (
    "Le relevé pour la paie {mois} doit d'abord être validé : il fige les absences et les heures "
    "supplémentaires du mois."
)
EN_CIRCUIT = "La clôture de ce mois est en cours de validation."
SCOLARITE_AUTRE = "La prime de scolarité de {annee} est déjà versée avec la paie {mois}."
SCOLARITE_DEJA = "La prime de scolarité est déjà versée avec ce mois."
SCOLARITE_ABSENTE = "La prime de scolarité n'est pas versée avec ce mois."
SANS_CHIFFRES = (
    "Cette clôture a été soumise avant l'enregistrement des chiffres de la paie : rejetez-la, puis "
    "soumettez-la à nouveau."
)
A_JUSTIFIER = (
    "{nombre} à corriger ou à justifier avant la clôture : {agents}. Voyez « Paie › État de "
    "contrôle »."
)
REJETEE = "Cette demande rejetée est conservée : soumettez la clôture depuis « Paie › Périodes »."


def _un_a_la_fois() -> None:
    """Opening and starting look at the other months: one at a time."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])


def _verrouiller(periode: PeriodePaie) -> PeriodePaie:
    """The period read again under its lock; its closing is then read after the lock."""
    return PeriodePaie.objects.select_for_update().get(pk=periode.pk)


def prochain_mois() -> date | None:
    """The only month that can be opened next; None when any can, before the first (D3)."""
    dernier = PeriodePaie.objects.order_by("-mois").first()
    return mois_suivant(dernier.mois) if dernier else None


@transaction.atomic
def ouvrir(mois: date, auteur) -> PeriodePaie:
    _un_a_la_fois()
    if mois.day != 1:
        raise ValidationError({"mois": [PERIODE_PREMIER_JOUR]})
    if PeriodePaie.objects.filter(mois=mois).exists():
        raise ValidationError({"mois": [PERIODE_EXISTE]})
    attendu = prochain_mois()
    if attendu is not None and mois != attendu:
        raise ValidationError({"mois": [MOIS_SUIVANT.format(mois=du_mois(attendu))]})
    ouverte = PeriodePaie.objects.filter(demarree_le=None).first()
    if ouverte is not None:
        raise ValidationError({"mois": [DEJA_OUVERTE.format(mois=du_mois(ouverte.mois))]})
    return PeriodePaie.objects.create(mois=mois, cree_par=auteur, modifie_par=auteur)


def blocage_demarrage(periode: PeriodePaie, precedente: PeriodePaie | None) -> str:
    """Why the month's work cannot start now; empty when it can (D4)."""
    if periode.demarree_le is not None:
        return DEJA_DEMARREE
    if precedente is not None and precedente.etat != EtatPeriode.CLOTUREE:
        return PRECEDENT_NON_CLOS.format(mois=du_mois(precedente.mois))
    return ""


@transaction.atomic
def demarrer(periode: PeriodePaie, auteur) -> PeriodePaie:
    _un_a_la_fois()
    periode = _verrouiller(periode)
    precedente = PeriodePaie.objects.filter(mois__lt=periode.mois).order_by("-mois").first()
    motif = blocage_demarrage(periode, precedente)
    if motif:
        raise ValidationError(motif)
    periode.demarree_le = timezone.now()
    periode.modifie_par = auteur
    periode.save()
    return periode


def blocage(periode: PeriodePaie) -> str:
    """Why the month takes no change and no closing request; empty when it does (D7, D9)."""
    if periode.etat == EtatPeriode.CLOTUREE:
        return PERIODE_CLOTUREE
    if periode.etat == EtatPeriode.OUVERTE:
        return NON_DEMARREE
    cloture = periode.cloture
    if cloture is not None and cloture.operation.statut in EN_COURS:
        return EN_CIRCUIT
    return ""


def sans_releve(periode: PeriodePaie, transmis: set[date] | None = None) -> str:
    """Why the month cannot be closed yet: its statement is not validated (variable items D4). A
    month before the first statement will never have one, and does not wait (D5)."""
    transmis = mois_transmis() if transmis is None else transmis
    if source(periode.mois, transmis) == Source.PROVISOIRE:
        return SANS_RELEVE.format(mois=du_mois(periode.mois))
    return ""


def verifier_modifiable(periode: PeriodePaie) -> PeriodePaie:
    """Call it, in a transaction, before writing anything that belongs to the month (D9): it holds
    the period's lock, so the closing cannot be submitted before that transaction ends."""
    periode = _verrouiller(periode)
    motif = blocage(periode)
    if motif:
        raise ValidationError(motif)
    return periode


@transaction.atomic
def verser_scolarite(periode: PeriodePaie, auteur) -> PeriodePaie:
    """Pay the year's school bonus with this month (family D6), until its closing is submitted."""
    _un_a_la_fois()  # two months of the same year
    periode = verifier_modifiable(periode)
    annee = periode.mois.year
    autre = VersementScolarite.objects.select_related("periode").filter(annee=annee).first()
    if autre is not None:
        if autre.periode_id == periode.pk:
            raise ValidationError(SCOLARITE_DEJA)
        raise ValidationError(SCOLARITE_AUTRE.format(annee=annee, mois=du_mois(autre.periode.mois)))
    VersementScolarite.objects.create(periode=periode, cree_par=auteur, modifie_par=auteur)
    return periode


@transaction.atomic
def retirer_scolarite(periode: PeriodePaie, auteur) -> PeriodePaie:
    periode = verifier_modifiable(periode)
    versement = VersementScolarite.objects.filter(periode=periode).first()
    if versement is None:
        raise ValidationError(SCOLARITE_ABSENTE)
    versement.delete(auteur=auteur)
    return periode


def controler(periode: PeriodePaie, paie, construits) -> dict | None:
    """The control report to save, or why the month cannot be closed (control report D14)."""
    try:
        rapport = controle.avant_cloture(periode, paie, construits)
    except ParametreManquant as error:
        raise ValidationError(str(error)) from error
    if rapport is None:
        return None
    if restants := controle.a_justifier(rapport):
        matricules = list(dict.fromkeys(ligne["matricule"] for ligne, _ in restants))
        pluriel = "s" if len(restants) > 1 else ""
        raise ValidationError(
            A_JUSTIFIER.format(
                nombre=f"{len(restants)} écart{pluriel} sans cause enregistrée",
                agents=", ".join(matricules[: bulletins.CITES])
                + ("…" if len(matricules) > bulletins.CITES else ""),
            )
        )
    return rapport


@transaction.atomic
def soumettre(periode: PeriodePaie, auteur) -> CloturePaie:
    """Save the month's figures (payroll run D1) and send its closing to the author's superior
    (D5, D6)."""
    periode = verifier_modifiable(periode)
    if motif := sans_releve(periode):
        raise ValidationError(motif)
    calcule_le = timezone.now()  # before reading anything: what changes since is looked at again
    prets.verrouiller()
    decomptes.verrouiller()
    paie = bulletins.calculer(periode.mois)
    construits = bulletins.construire(paie, auteur)
    rapport = controler(periode, paie, construits)
    rejetee = periode.cloture
    if rejetee is not None:
        rejetee.remplace = True
        rejetee.modifie_par = auteur
        rejetee.save(update_fields=["remplace"])
    qui = {"cree_par": auteur, "modifie_par": auteur}
    operation = Operation.objects.create(
        type_operation=TypeOperation.CLOTURE_PAIE, auteur=auteur, **qui
    )
    cloture = CloturePaie.objects.create(
        periode=periode,
        operation=operation,
        controle=rapport,
        calcule_le=calcule_le,
        **qui,
        **bulletins.chiffres(paie),
    )
    bulletins.enregistrer(cloture, construits)
    cloture.operation = services.soumettre(operation, auteur)
    return cloture


def verifier_cloture(operation: Operation) -> list[str]:
    """What stops a closing at its submission, validation and approval (D7, variable items D4,
    payroll run D5)."""
    if operation.type_operation != TypeOperation.CLOTURE_PAIE:
        return []
    if operation.statut == StatutOperation.REJETEE:
        return [REJETEE]
    if operation.cloture_paie.calcul is None:
        return [SANS_CHIFFRES]
    periode = operation.cloture_paie.periode
    motif = sans_releve(periode) if periode.demarree_le else NON_DEMARREE
    return [motif] if motif else []
