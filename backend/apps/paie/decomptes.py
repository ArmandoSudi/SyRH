"""The final settlement of the agents who leave (specs/2026-12-17-final-settlement).

- saisir(), corriger(), retirer() and annuler() are the only writers. An entry is submitted at once;
  a rejected one is corrected, which submits it again, or withdrawn; one validated but not paid can
  be cancelled (D1, D5).
- proposition() gives the days of leave to pay: the balance on the last day of service (D3).
- A décompte is paid once a closing submitted or validated holds its payslip (D7). Nothing of it is
  stored on the décompte.
- estimer() runs the pay engine on the month with a décompte that is not saved (D17).

A décompte is locked before it is cancelled, and by the closing that pays it."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Sum

from apps.agents import conges
from apps.agents.models import Agent, Sortie, validee
from apps.validations import services
from apps.validations.models import DECOMPTES, EN_COURS, Operation, StatutOperation, TypeOperation

from .models import (
    DECOMPTE_ANNULATION,
    DECOMPTE_DOUBLE,
    JOURS_CONGE,
    JOURS_CONGE_MAX,
    MONTANT_POSITIF,
    PRET_RETIRE,
    STATUTS_RETENUS,
    BulletinPaie,
    DecompteFinal,
    LigneDecompte,
    ModeCalcul,
    NatureRubrique,
    RubriquePaie,
)
from .prets import CENTIMES, PAS_REJETE, REQUIS, TROP_GRAND, derniers_nets, prochain_mois
from .reglement import du_brouillon

S = StatutOperation
ZERO = Decimal(0)

SANS_SORTIE = "La sortie de cet agent n'est pas validée : le décompte final la suit."
DEJA_OUVERT = {
    S.VALIDEE: "Un décompte final de cet agent attend déjà son paiement.",
    S.REJETEE: "Un décompte final de cet agent a été rejeté : corrigez-le ou retirez-le.",
}
EN_VALIDATION = "Un décompte final de cet agent attend déjà sa validation."
MOTIF_JOURS = (
    "Le nombre de jours n'est pas celui du solde de congé ({jours}) : indiquez pourquoi, en 10 "
    "caractères au moins."
)
MOTIF_LONG = "Le motif ne dépasse pas 255 caractères."
MOTIF_COURT = "Indiquez le motif, en 3 caractères au moins."
MOTIF_ANNULATION = "Indiquez le motif de l'annulation, en 10 caractères au moins."
RUBRIQUE_REFUSEE = "Choisissez une rubrique de gain ou de retenue, saisie en montant et ouverte."
TROP_RETENU = "Les retenues dépassent cette paie de {exces} USD : réduisez celles du décompte."
SOLDE_CHANGE = (
    "Le solde de congé a changé depuis la saisie ({avant} → {apres}) : rejetez le décompte pour le "
    "corriger."
)
DEJA_PAYE = "Ce décompte est déjà dans une paie soumise ou clôturée."


def sortie_de(agent: Agent) -> Sortie | None:
    """The agent's validated exit (D2)."""
    sortie = Sortie.objects.filter(agent=agent).select_related("motif", "operation").first()
    return sortie if sortie is not None and validee(sortie) else None


def mois_de_paiement(sortie: Sortie) -> date:
    """The first month that can pay a décompte entered now (D7)."""
    return max(sortie.date_sortie.replace(day=1), prochain_mois())


# The leave.


@dataclass(frozen=True)
class Proposition:
    """D3, D6: the balance on the last day of service, and what is left of it to pay."""

    solde: Decimal | None
    deja_payes: Decimal

    @property
    def jours(self) -> Decimal:
        return max(ZERO, (self.solde or ZERO) - self.deja_payes)


def solde_de_conge(sortie: Sortie) -> Decimal | None:
    agent = conges.agent_pour_conges(sortie.agent_id)
    solde = conges.solde(agent, sortie.date_sortie)
    return None if solde is None else solde.quantize(Decimal("0.1"))


def payes():
    """The payslips that pay a décompte: those of a closing submitted or validated (D7)."""
    return BulletinPaie.objects.filter(
        decompte__isnull=False,
        cloture__remplace=False,
        cloture__operation__statut__in=STATUTS_RETENUS,
    )


def proposition(sortie: Sortie) -> Proposition:
    regles = DecompteFinal.objects.filter(
        agent_id=sortie.agent_id, pk__in=payes().values("decompte")
    )
    deja = regles.aggregate(jours=Sum("jours_conge"))["jours"]
    return Proposition(solde_de_conge(sortie), deja or ZERO)


# Entering.


def ouvert(agent: Agent) -> DecompteFinal | None:
    """The décompte that is not paid yet, at most one per agent (D6)."""
    return (
        DecompteFinal.objects.filter(agent=agent, retire=False)
        .exclude(pk__in=payes().values("decompte"))
        .select_related("operation")
        .first()
    )


def _nombre(valeur, message: str) -> Decimal | None:
    try:
        nombre = Decimal(str(valeur))
    except InvalidOperation:
        raise ValidationError(message) from None
    if not nombre.is_finite():
        raise ValidationError(message)
    return nombre


def _jours(valeur) -> Decimal:
    if valeur in (None, ""):
        raise ValidationError(REQUIS)
    jours = _nombre(valeur, JOURS_CONGE)
    if not ZERO <= jours <= JOURS_CONGE_MAX or jours % Decimal("0.5"):
        raise ValidationError(JOURS_CONGE)
    return jours.quantize(Decimal("0.1"))


def _montant(valeur) -> Decimal:
    if valeur in (None, ""):
        raise ValidationError(REQUIS)
    montant = _nombre(valeur, CENTIMES)
    colonne = LigneDecompte._meta.get_field("montant")
    if montant <= 0:
        raise ValidationError(MONTANT_POSITIF)
    if montant >= Decimal(10) ** (colonne.max_digits - colonne.decimal_places):
        raise ValidationError(TROP_GRAND)
    if montant != montant.quantize(Decimal("0.01")):
        raise ValidationError(CENTIMES)
    return montant.quantize(Decimal("0.01"))


def _texte(valeur, minimum: int, court: str) -> str:
    texte = " ".join(str(valeur or "").split())
    if len(texte) < minimum:
        raise ValidationError(court)
    if len(texte) > 255:
        raise ValidationError(MOTIF_LONG)
    return texte


def rubriques_saisies(mois: date):
    """What a line can be: a gain or a deduction typed as an amount, open that month (D4)."""
    return RubriquePaie.objects.ouvertes(mois).filter(
        mode_calcul=ModeCalcul.MONTANT_SAISI,
        nature__in=(NatureRubrique.GAIN, NatureRubrique.RETENUE),
    )


def _lignes(donnees: list[dict], mois: date, errors: dict) -> list[LigneDecompte]:
    """The errors are keyed by line: « lignes.0.montant »."""
    permises = {r.pk: r for r in rubriques_saisies(mois)}
    lignes, vues = [], set()
    for rang, donnee in enumerate(donnees):
        ligne = LigneDecompte(rubrique=permises.get(donnee.get("rubrique")))

        def lire(champ, faire, rang=rang, ligne=ligne):
            try:
                setattr(ligne, champ, faire())
            except ValidationError as error:
                errors[f"lignes.{rang}.{champ}"] = error.messages

        if ligne.rubrique_id is None:
            errors[f"lignes.{rang}.rubrique"] = [RUBRIQUE_REFUSEE]
        elif ligne.rubrique_id in vues:
            errors[f"lignes.{rang}.rubrique"] = [DECOMPTE_DOUBLE]
        vues.add(ligne.rubrique_id)
        lire("montant", lambda d=donnee: _montant(d.get("montant")))
        lire("motif", lambda d=donnee: _texte(d.get("motif"), 3, MOTIF_COURT))
        lignes.append(ligne)
    return lignes


def _valeurs(
    decompte: DecompteFinal, donnees: dict, *, brouillon: bool = False
) -> list[LigneDecompte]:
    """Fill the décompte and give its lines, none saved. A draft, for the estimate, may miss its
    reasons."""
    sortie = sortie_de(decompte.agent)
    if sortie is None:
        raise ValidationError({"agent": [SANS_SORTIE]})
    errors: dict[str, list[str]] = {}
    propose = proposition(sortie)
    decompte.solde_conge = propose.solde
    try:
        decompte.jours_conge = _jours(donnees.get("jours_conge"))
    except ValidationError as error:
        errors["jours_conge"] = error.messages
    else:
        decompte.motif_conge = ""
        if decompte.jours_conge != propose.jours:
            court = MOTIF_JOURS.format(jours=conges.jours_libelle(propose.jours))
            try:
                decompte.motif_conge = _texte(donnees.get("motif_conge"), 10, court)
            except ValidationError as error:
                errors["motif_conge"] = error.messages
    lignes = _lignes(donnees.get("lignes") or [], mois_de_paiement(sortie), errors)
    if brouillon:
        errors = {champ: textes for champ, textes in errors.items() if "motif" not in champ}
    if errors:
        raise ValidationError(errors)
    return lignes


# The estimate.


def estimer(decompte: DecompteFinal, sortie: Sortie, lignes: list[LigneDecompte]):
    """The agent's pay of the month with this décompte, and that month (D17)."""
    from .calcul_mois import PaieDuMois  # it reads the loans, which read the closings

    mois = mois_de_paiement(sortie)
    paie = PaieDuMois.calculer(
        mois, [decompte.agent_id], reglements=du_brouillon(decompte, sortie, lignes)
    )
    return mois, next((p for p in paie.lignes if p.agent.pk == decompte.agent_id), None)


def brouillon(agent: Agent, donnees: dict):
    """The estimate of what is being typed; the days proposed when none is given."""
    sortie = sortie_de(agent)
    if sortie is None:
        raise ValidationError({"agent": [SANS_SORTIE]})
    propose = proposition(sortie)
    decompte = DecompteFinal(agent=agent)
    if donnees.get("jours_conge") is None:
        donnees = {**donnees, "jours_conge": propose.jours}
    lignes = _valeurs(decompte, donnees, brouillon=True)
    return propose, *estimer(decompte, sortie, lignes)


def _verifier_retenues(decompte: DecompteFinal, lignes: list[LigneDecompte]) -> None:
    """D12: a typed deduction larger than the pay would stop the closing."""
    if not any(li.rubrique.nature == NatureRubrique.RETENUE for li in lignes):
        return
    _, paie = estimer(decompte, sortie_de(decompte.agent), lignes)
    if paie is not None and paie.exces:
        texte = TROP_RETENU.format(exces=f"{paie.exces:.2f}".replace(".", ","))
        raise ValidationError({"lignes": [texte]})


def _enregistrer(decompte: DecompteFinal, lignes: list[LigneDecompte], auteur) -> None:
    _verifier_retenues(decompte, lignes)
    decompte.modifie_par = auteur
    decompte.save()
    for ancienne in decompte.lignes.all():
        ancienne.delete(auteur=auteur)
    for ligne in lignes:
        ligne.decompte = decompte
        ligne.cree_par = ligne.modifie_par = auteur
        ligne.save()
    decompte.operation = services.soumettre(decompte.operation, auteur)


@transaction.atomic
def saisir(agent: Agent, donnees: dict, auteur) -> DecompteFinal:
    agent = Agent.objects.select_for_update(of=("self",)).get(pk=agent.pk)  # one at a time (D6)
    if (autre := ouvert(agent)) is not None:
        raison = DEJA_OUVERT.get(autre.operation.statut, EN_VALIDATION)
        raise ValidationError({"agent": [raison]})
    decompte = DecompteFinal(agent=agent, cree_par=auteur)
    lignes = _valeurs(decompte, donnees)
    decompte.operation = Operation.objects.create(
        type_operation=TypeOperation.DECOMPTE_FINAL, agent=agent, auteur=auteur, cree_par=auteur,
        modifie_par=auteur,
    )  # fmt: skip
    _enregistrer(decompte, lignes, auteur)
    return decompte


def _rejete(decompte: DecompteFinal) -> DecompteFinal:
    """Read again under the lock of its operation, when it is still a rejected entry."""
    operation = Operation.objects.select_for_update().get(pk=decompte.operation_id)
    decompte = DecompteFinal.objects.select_related("agent").get(pk=decompte.pk)
    decompte.operation = operation
    if decompte.retire or operation.statut != S.REJETEE:
        raise ValidationError(PAS_REJETE)
    return decompte


@transaction.atomic
def corriger(decompte: DecompteFinal, donnees: dict, auteur) -> DecompteFinal:
    """Correct a rejected décompte and submit it again. Whoever corrects it becomes its author, and
    cannot validate it (D5)."""
    decompte = _rejete(decompte)
    lignes = _valeurs(decompte, donnees)
    operation = decompte.operation
    if operation.auteur_id != auteur.pk:
        operation.auteur = operation.modifie_par = auteur
        operation.save(update_fields=["auteur"])
    _enregistrer(decompte, lignes, auteur)
    return decompte


@transaction.atomic
def retirer(decompte: DecompteFinal, auteur) -> None:
    decompte = _rejete(decompte)
    decompte.retire = True
    decompte.modifie_par = auteur
    decompte.save(update_fields=["retire"])


@transaction.atomic
def annuler(decompte: DecompteFinal, motif: str, auteur) -> None:
    """Give up a validated décompte that no closing holds (D5)."""
    decompte = (
        DecompteFinal.objects.select_for_update(of=("self",))
        .select_related("operation")
        .get(pk=decompte.pk)
    )
    if decompte.retire or decompte.operation.statut != S.VALIDEE:
        raise ValidationError(DECOMPTE_ANNULATION)
    if payes().filter(decompte=decompte).exists():
        raise ValidationError(DEJA_PAYE)
    try:
        decompte.motif_annulation = _texte(motif, 10, MOTIF_ANNULATION)
    except ValidationError as error:
        raise ValidationError({"motif": error.messages}) from error
    decompte.retire = True
    decompte.modifie_par = auteur
    decompte.save(update_fields=["retire", "motif_annulation"])


def verrouiller() -> None:
    """Call it in the transaction that saves a month's payslips, before computing them: no décompte
    is cancelled meanwhile."""
    list(DecompteFinal.objects.select_for_update().order_by("pk").values_list("pk", flat=True))


# The circuit.


def verifier_decompte(operation: Operation) -> list[str]:
    """What stops a décompte at its submission and at each decision (D2, D3)."""
    if operation.type_operation not in DECOMPTES:
        return []
    decompte = operation.decompte_final
    if decompte.retire:
        return [PRET_RETIRE]
    if not connection.in_atomic_block:  # the page that lists it: a decision reads the rest
        return []
    sortie = sortie_de(decompte.agent)
    if sortie is None:
        return [SANS_SORTIE]
    solde = solde_de_conge(sortie)
    if solde != decompte.solde_conge and operation.statut in EN_COURS:
        avant, apres = (
            "aucun" if s is None else conges.jours_libelle(s) for s in (decompte.solde_conge, solde)
        )
        return [SOLDE_CHANGE.format(avant=avant, apres=apres)]
    return []


def decrire(decompte: DecompteFinal) -> dict:
    return {
        "jours_conge": float(decompte.jours_conge),
        "solde_conge": None if decompte.solde_conge is None else float(decompte.solde_conge),
        "motif_conge": decompte.motif_conge,
        "lignes": [
            {
                "rubrique": li.rubrique_id,
                "libelle": li.rubrique.libelle,
                "nature": li.rubrique.nature,
                "montant": f"{li.montant:.2f}",
                "motif": li.motif,
            }
            for li in decompte.lignes.all()
        ],
    }


def pour_validations(operations: Iterable[Operation]) -> dict[int, dict]:
    """By operation, what « Validations » shows to whoever opens Paie (D20)."""
    ids = [op.pk for op in operations if op.type_operation in DECOMPTES]
    if not ids:
        return {}
    decomptes = list(
        DecompteFinal.objects.filter(operation__in=ids).prefetch_related("lignes__rubrique")
    )
    agents = [d.agent_id for d in decomptes]
    sorties = {s.agent_id: s for s in Sortie.objects.filter(agent__in=agents)}
    nets = derniers_nets(agents)
    return {
        d.operation_id: {
            **decrire(d),
            "sortie": sorties[d.agent_id].date_sortie,
            "dernier_net": nets.get(d.agent_id),
        }
        for d in decomptes
    }
