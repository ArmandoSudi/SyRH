"""The switch from the official payroll to SyRH's (parallel run D17 to D19,
specs/2026-12-22-parallel-run): what it waits for, its submission, what stops its approval."""

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.agents.jours_paie import mois_suivant
from apps.agents.releves import du_mois
from apps.validations import services
from apps.validations.models import EN_COURS, Operation, StatutOperation, TypeOperation

from . import double_comparaison, double_paie
from .ecarts import nom_mois
from .models import BasculePaie, EtatPeriode, PeriodePaie

DEUX_MOIS = (
    "La bascule demande deux mois de la double paie clôturés dans SyRH, l'un après l'autre. Mois "
    "clôturés : {nombre}."
)
SANS_OFFICIEL = "{mois} : importez les chiffres de la paie officielle."
A_EXPLIQUER = "{mois} : {nombre} à expliquer."
CLOTURE_EN_CIRCUIT = (
    "La clôture {mois} est en cours de validation : attendez la décision avant la bascule."
)
MOIS_CLOS_DEPUIS = (
    "La paie {mois} a été clôturée depuis la soumission : rejetez la bascule, puis soumettez-la de "
    "nouveau."
)
REJETEE = "Soumettez de nouveau la bascule depuis « Paie › Double paie »."


def _titre(mois) -> str:
    return nom_mois(f"{mois:%Y-%m}").capitalize()


def etat(rapport: dict) -> dict:
    """What the page and the approvers read of a month compared."""
    champs = ("mois", "totaux", "compares", "differents", "ecarts", "a_expliquer", "causes")
    return {champ: rapport[champ] for champ in champs}


def comparer_clos(periodes: list[PeriodePaie]) -> dict[int, dict]:
    """By period, the comparison of the closed months that have both figures."""
    resultat = {}
    for periode in periodes:
        if periode.etat == EtatPeriode.CLOTUREE and periode.cloture.calcul is not None:
            rapport = double_comparaison.comparer(periode)
            if rapport["officiel"] is not None:
                resultat[periode.pk] = etat(rapport)
    return resultat


def mois_de_la_double() -> list[PeriodePaie]:
    plage = double_paie.plage()
    toutes = PeriodePaie.objects.prefetch_related("clotures__operation").order_by("mois")
    return [p for p in toutes if plage is not None and p.mois in plage]


def _deux_derniers(periodes: list[PeriodePaie]) -> list[PeriodePaie]:
    """The months follow one another: a period opens only after the one before it."""
    return [p for p in periodes if p.etat == EtatPeriode.CLOTUREE][-2:]


def manques(periodes: list[PeriodePaie], etats: dict[int, dict]) -> list[str]:
    """What the switch still waits for, month by month (D17); empty when it can be submitted."""
    derniers = _deux_derniers(periodes)
    raisons = []
    if len(derniers) < 2:
        raisons.append(DEUX_MOIS.format(nombre=len(derniers)))
    for periode in derniers:
        if (compare := etats.get(periode.pk)) is None:
            raisons.append(SANS_OFFICIEL.format(mois=_titre(periode.mois)))
        elif reste := compare["a_expliquer"]:
            nombre = f"{reste} écart{'s' if reste > 1 else ''}"
            raisons.append(A_EXPLIQUER.format(mois=_titre(periode.mois), nombre=nombre))
    # The figures of a closing already submitted settle the months of the run: SyRH must not pay
    # them (D20).
    for periode in periodes:
        cloture = periode.cloture
        if cloture is not None and cloture.operation.statut in EN_COURS:
            raisons.append(CLOTURE_EN_CIRCUIT.format(mois=du_mois(periode.mois)))
    return raisons


@transaction.atomic
def soumettre(auteur) -> BasculePaie:
    double = double_paie.verrouiller()
    periodes = mois_de_la_double()
    derniers = _deux_derniers(periodes)
    etats = comparer_clos(derniers)
    if raisons := manques(periodes, etats):
        raise ValidationError(raisons)
    rejetee = double_paie.bascule(double)
    if rejetee is not None:
        rejetee.remplace, rejetee.modifie_par = True, auteur
        rejetee.save(update_fields=["remplace"])
    qui = {"cree_par": auteur, "modifie_par": auteur}
    operation = Operation.objects.create(
        type_operation=TypeOperation.BASCULE_PAIE, auteur=auteur, **qui
    )
    bascule = BasculePaie.objects.create(
        double=double,
        operation=operation,
        mois=mois_suivant(derniers[-1].mois),
        resume=[etats[p.pk] for p in derniers],
        **qui,
    )
    bascule.operation = services.soumettre(operation, auteur)
    return bascule


def verifier_bascule(operation: Operation) -> list[str]:
    """What stops a switch at its submission, validation and approval."""
    if operation.type_operation != TypeOperation.BASCULE_PAIE:
        return []
    if operation.statut == StatutOperation.REJETEE:
        return [REJETEE]
    bascule = operation.bascule_paie
    # The lock a closing takes to be submitted: none starts until this transaction ends. A page
    # that only shows the reasons has no transaction.
    if connection.in_atomic_block:
        list(PeriodePaie.objects.select_for_update().filter(mois__gte=bascule.mois))
    periodes = mois_de_la_double()
    derniers = _deux_derniers(periodes)
    if derniers and derniers[-1].mois >= bascule.mois:
        return [MOIS_CLOS_DEPUIS.format(mois=du_mois(derniers[-1].mois))]
    return manques(periodes, comparer_clos(derniers))
