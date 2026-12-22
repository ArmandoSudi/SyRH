"""The parallel run (specs/2026-12-22-parallel-run): which months the official payroll still pays,
its start and its cancellation (D1, D2), the import of the official figures (D6 to D9).

plage() is the one place that says whether SyRH pays a month (D4, D19)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.agents.releves import du_mois
from apps.validations.models import EN_COURS, StatutOperation

from .models import (
    DOUBLE_DEMARREE,
    BasculePaie,
    DoublePaie,
    EtatPeriode,
    ExplicationDouble,
    PaieOfficielle,
    PeriodePaie,
)

PAS_DE_DOUBLE = "Aucune double paie n'est en cours."
MOIS_CLOS = "La paie {mois} est clôturée : choisissez un mois qui ne l'est pas."
MOIS_EN_CIRCUIT = (
    "La clôture {mois} est en cours de validation : attendez la décision, ou choisissez le mois "
    "suivant."
)
MOIS_INCONNU = "Ouvrez d'abord ce mois dans « Paie › Périodes »."
DEJA_CLOS = "La paie {mois} est clôturée : la double paie ne peut plus être annulée."
HORS_DOUBLE = "La paie {mois} ne fait pas partie de la double paie."
BASCULE_EN_CIRCUIT = "La bascule est en cours de validation : la double paie ne change plus."
BASCULE_FAITE = "La bascule est approuvée : la double paie ne change plus."
PAS_PAYE_PAR_SYRH = (
    "La paie {mois} fait partie de la double paie : c'est la paie officielle qui paie ce mois. "
    "SyRH ne prépare ni virement ni courriel."
)
AVIS_DECLARATIONS = (
    "Double paie : la paie officielle paie ce mois et fait ses déclarations. Ces chiffres sont "
    "ceux de SyRH, pour comparaison."
)


@dataclass(frozen=True)
class Plage:
    """The months of the run: from `debut`, until the first month SyRH pays when it is known."""

    debut: date
    fin: date | None

    def __contains__(self, mois: date) -> bool:
        return mois >= self.debut and (self.fin is None or mois < self.fin)


def plage() -> Plage | None:
    debut = DoublePaie.objects.values_list("premier_mois", flat=True).first()
    if debut is None:
        return None
    fin = (
        BasculePaie.objects.filter(operation__statut=StatutOperation.VALIDEE)
        .values_list("mois", flat=True)
        .first()
    )
    return Plage(debut, fin)


def en_double(mois: date) -> bool:
    connue = plage()
    return connue is not None and mois in connue


def refus_de_payer(mois: date) -> str:
    """Why SyRH sends no money and no payslip for the month, or "" (D4)."""
    return PAS_PAYE_PAR_SYRH.format(mois=du_mois(mois)) if en_double(mois) else ""


# Writing.


def bascule(double: DoublePaie) -> BasculePaie | None:
    """The current submission of the switch, rejected or not."""
    return double.bascules.filter(remplace=False).select_related("operation").first()


def verrou(double: DoublePaie) -> str:
    """Why nothing of the run can change now, or "" (D9, D16, D18)."""
    actuelle = bascule(double)
    if actuelle is None:
        return ""
    if actuelle.operation.statut == StatutOperation.VALIDEE:
        return BASCULE_FAITE
    return BASCULE_EN_CIRCUIT if actuelle.operation.statut in EN_COURS else ""


def verrouiller() -> DoublePaie:
    """Call it, in a transaction, before writing anything of the run."""
    double = DoublePaie.objects.select_for_update().first()
    if double is None:
        raise ValidationError(PAS_DE_DOUBLE)
    if motif := verrou(double):
        raise ValidationError(motif)
    return double


def verifier_mois(periode: PeriodePaie) -> None:
    if not en_double(periode.mois):
        raise ValidationError({"mois": [HORS_DOUBLE.format(mois=du_mois(periode.mois))]})


def mois_possibles() -> list[date]:
    """The months the run can start with (D1)."""
    return [
        p.mois
        for p in PeriodePaie.objects.prefetch_related("clotures__operation").order_by("mois")
        if not _refus_debut(p)
    ]


def _refus_debut(periode: PeriodePaie) -> str:
    if periode.etat == EtatPeriode.CLOTUREE:
        return MOIS_CLOS.format(mois=du_mois(periode.mois))
    cloture = periode.cloture
    if cloture is not None and cloture.operation.statut in EN_COURS:
        return MOIS_EN_CIRCUIT.format(mois=du_mois(periode.mois))
    return ""


@transaction.atomic
def demarrer(mois: date, auteur) -> DoublePaie:
    periode = PeriodePaie.objects.select_for_update().filter(mois=mois).first()
    if periode is None:
        raise ValidationError({"mois": [MOIS_INCONNU]})
    if motif := _refus_debut(periode):
        raise ValidationError({"mois": [motif]})
    if DoublePaie.objects.exists():
        raise ValidationError(DOUBLE_DEMARREE)
    return DoublePaie.objects.create(pk=1, premier_mois=mois, cree_par=auteur, modifie_par=auteur)


@transaction.atomic
def annuler(auteur) -> None:
    """Started by mistake (D2): its imports and explanations go with it; the audit log keeps the
    explanations, and that there were imports."""
    double = verrouiller()
    periodes = PeriodePaie.objects.filter(mois__gte=double.premier_mois).order_by("mois")
    # The lock keeps a closing from being approved meanwhile unseen: its state is read after.
    for periode in periodes.select_for_update():
        if periode.etat == EtatPeriode.CLOTUREE:
            raise ValidationError(DEJA_CLOS.format(mois=du_mois(periode.mois)))
    for explication in ExplicationDouble.objects.all():
        explication.delete(auteur=auteur)
    for officielle in PaieOfficielle.objects.all():
        officielle.delete(auteur=auteur)
    # A run whose months are not closed never had a switch.
    double.delete(auteur=auteur)


@transaction.atomic
def importer(periode: PeriodePaie, contenu: bytes, auteur) -> PaieOfficielle:
    """Read a filled template and replace the month's official figures (D8, D9)."""
    from . import double_fichier

    verrouiller()
    verifier_mois(periode)
    donnees = double_fichier.lire(contenu, periode.mois)
    net = sum((Decimal(a["net"]) for a in donnees["agents"].values()), Decimal("0.00"))
    officielle = PaieOfficielle.objects.filter(periode=periode).first() or PaieOfficielle(
        periode=periode, cree_par=auteur
    )
    officielle.agents = len(donnees["agents"])
    officielle.net, officielle.donnees, officielle.modifie_par = net, donnees, auteur
    officielle.save()
    return officielle
