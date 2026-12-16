"""Accepting an anomaly of the control report in writing (control report D12, D13,
specs/2026-12-16-control-report), until the month's closing is submitted."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.agents.models import Agent

from . import controle
from .models import JustificationEcart, PeriodePaie
from .periodes import verifier_modifiable

MINIMUM, MAXIMUM = 10, 500
TROP_COURT = f"Écrivez la justification en {MINIMUM} caractères au moins."
TROP_LONG = f"La justification ne dépasse pas {MAXIMUM} caractères."
PAS_D_ANOMALIE = "Cet écart n'est plus à justifier : rechargez l'état de contrôle."
DEJA_RETIREE = "Cette justification a déjà été retirée."


@transaction.atomic
def justifier(periode: PeriodePaie, agent: Agent, cause: str, motif: str, auteur) -> dict:
    """Write the justification of an anomaly, or correct it; what the report then shows of it."""
    periode = verifier_modifiable(periode)
    motif = " ".join(str(motif or "").split())
    if len(motif) < MINIMUM:
        raise ValidationError({"motif": [TROP_COURT]})
    if len(motif) > MAXIMUM:
        raise ValidationError({"motif": [TROP_LONG]})
    rapport = controle.lire(periode, agents=[agent.pk]).rapport
    constats = {c["code"]: c["detail"] for _, c in controle.anomalies(rapport)} if rapport else {}
    constat = constats.get(cause)
    if constat is None:
        raise ValidationError(PAS_D_ANOMALIE)
    ecrite = JustificationEcart.objects.filter(periode=periode, agent=agent, cause=cause).first()
    if ecrite is None:
        ecrite = JustificationEcart(periode=periode, agent=agent, cause=cause, cree_par=auteur)
    ecrite.constat, ecrite.motif, ecrite.modifie_par = constat, motif, auteur
    ecrite.save()
    return controle.reponse_justification(ecrite, constat)


@transaction.atomic
def retirer(justification: JustificationEcart, auteur) -> None:
    """Delete it for good; the audit log keeps it."""
    verifier_modifiable(justification.periode)
    actuelle = JustificationEcart.objects.filter(pk=justification.pk).first()
    if actuelle is None:
        raise ValidationError(DEJA_RETIREE)
    actuelle.delete(auteur=auteur)
