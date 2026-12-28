"""The loans and the advances of the ARPTC, and their monthly instalments
(specs/2026-12-16-advances-and-loans).

- saisir(), changer(), corriger() and retirer() are the only writers. An entry is submitted at once;
  a rejected one is corrected, which submits it again, or withdrawn (D1, D5, D13).
- Compte says what a loan has repaid and has left, read from the saved payslips and the validated
  changes (D7). Nothing of it is stored.
- Prets.du_mois() reads the loans of a month; prestation.calculer() then asks for each agent's, last
  of all, as far as the net pay allows (D8 to D11).

A loan is locked before what it has left is read for a decision: by the validation of a change, and
by the closing, which withholds an instalment."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.db.models import Prefetch, Q, Sum
from django.utils import timezone

from apps.agents.documents import clean_original_name, lire_fichier
from apps.agents.jours_paie import mois_suivant
from apps.agents.models import VALIDEE, Agent, CompteBancaire, Sortie, StatutAgent, ferme_le
from apps.agents.releves import du_mois
from apps.referentiels.models import Banque
from apps.validations import services
from apps.validations.models import EN_COURS, PRETS, Operation, StatutOperation, TypeOperation

from .models import (
    MOIS_PRET,
    MOIS_PRET_MAX,
    MOIS_SUSPENSION,
    MOIS_SUSPENSION_MAX,
    MONTANT_POSITIF,
    PREMIER_JOUR,
    PRET_RETIRE,
    STATUTS_RETENUS,
    BulletinPaie,
    CausePret,
    ChangementPret,
    GenreChangement,
    LigneBulletin,
    NaturePret,
    PeriodePaie,
    Pret,
    RubriquePaie,
)

S = StatutOperation
G = GenreChangement
ZERO = Decimal("0.00")

REQUIS = "Ce champ est requis."
CENTIMES = "Indiquez un montant avec deux décimales au plus."
TROP_GRAND = "Ce montant est trop grand."
TROP_PETIT = "Ce montant est trop petit pour ce nombre de mois."
MOTIF_COURT = "Indiquez le motif, en 10 caractères au moins."
MOTIF_LONG = "Le motif ne dépasse pas 255 caractères."
MOIS_PRIS = "La paie {mois} est déjà soumise ou clôturée : choisissez un mois suivant."
PAS_PAYE = "Cet agent n'est pas en service : aucune paie ne pourrait retenir ce prêt."
PAS_REJETE = "Seule une saisie rejetée se corrige ou se retire."
PAS_VALIDE = "Ce prêt n'est pas validé."
DEJA_SOLDE = "Il ne reste rien à retenir sur ce prêt."
SAISIE_OUVERTE = {
    True: "Un changement de ce prêt attend déjà sa validation.",
    False: "Un changement de ce prêt a été rejeté : corrigez-le ou retirez-le.",
}
TROP_REMBOURSE = "Il ne reste que {reste} USD à rembourser."
DATE_FUTURE = "Le remboursement ne peut pas être reçu après aujourd'hui."
SUSPENSION_PASSEE = "Tous les mois de cette suspension sont déjà soumis ou clôturés."
# A bank's loan (bank loan deductions D2 to D6).
BANQUE_REQUISE = "Choisissez la banque qui a prêté."
BANQUE_FERMEE = "Cette banque est fermée."
CAUSE_REQUISE = "Choisissez la cause : décès ou changement de banque."
REFERENCE_LONGUE = "La référence ne dépasse pas 50 caractères."
COURRIER_REQUIS = "Joignez le courrier de la banque."
PAS_DECEDE = "Le décès de cet agent n'est pas validé : validez d'abord sa sortie."
MEME_BANQUE = (
    "Cet agent est payé par cette banque : elle retient elle-même ses mensualités. Enregistrez "
    "d'abord son nouveau compte."
)


# What a loan has left.


@dataclass
class Compte:
    """A validated loan, what it has repaid and what stops it. `retenu` counts the payslips of the
    closings submitted or validated, up to a month when there is one."""

    pret: Pret
    retenu: Decimal = ZERO
    rembourse: Decimal = ZERO
    arrete: bool = False
    suspendus: set[date] = field(default_factory=set)

    @property
    def solde(self) -> Decimal:
        """What was not repaid, withheld again or not."""
        return max(ZERO, self.pret.montant - self.retenu - self.rembourse)

    @property
    def reste(self) -> Decimal:
        """What the next pays still have to withhold."""
        return ZERO if self.arrete else self.solde

    def du(self, mois: date) -> Decimal:
        """The instalment of a month (D8)."""
        if mois < self.pret.premier_mois or mois in self.suspendus:
            return ZERO
        return min(self.pret.mensualite, self.reste)

    def fin_prevue(self, prochain: date) -> date | None:
        """The month of the last instalment, when each pay can bear its own."""
        if not self.reste:
            return None
        mois, reste = max(prochain, self.pret.premier_mois), self.reste
        while True:
            if mois not in self.suspendus:
                reste -= self.pret.mensualite
                if reste <= 0:
                    return mois
            mois = mois_suivant(mois)


def mois_couverts(changement: ChangementPret) -> list[date]:
    mois, couverts = changement.premier_mois, []
    for _ in range(changement.nombre_mois):
        couverts.append(mois)
        mois = mois_suivant(mois)
    return couverts


def comptes(prets: Iterable[Pret], avant: date | None = None) -> dict[int, Compte]:
    """By loan, in two queries. `avant`: without the payslips of that month and later."""
    resultat = {pret.pk: Compte(pret) for pret in prets}
    lignes = LigneBulletin.objects.filter(
        pret__in=resultat,
        bulletin__cloture__remplace=False,
        bulletin__cloture__operation__statut__in=STATUTS_RETENUS,
    )
    if avant is not None:
        lignes = lignes.filter(bulletin__cloture__periode__mois__lt=avant)
    for pk, somme in lignes.order_by().values_list("pret").annotate(Sum("montant")):
        resultat[pk].retenu = somme
    for changement in ChangementPret.objects.filter(pret__in=resultat, operation__statut=S.VALIDEE):
        compte = resultat[changement.pret_id]
        if changement.genre == G.SUSPENSION:
            compte.suspendus.update(mois_couverts(changement))
        elif changement.genre == G.REMBOURSEMENT:
            compte.rembourse += changement.montant
        else:
            compte.arrete = True
    return resultat


def dernier_mois_pris() -> date | None:
    """The last month submitted or closed: no loan can change it any more."""
    return (
        PeriodePaie.objects.filter(
            clotures__remplace=False, clotures__operation__statut__in=STATUTS_RETENUS
        )
        .order_by("-mois")
        .values_list("mois", flat=True)
        .first()
    )


def prochain_mois() -> date:
    """The next pay that can withhold an instalment."""
    pris = dernier_mois_pris()
    if pris is not None:
        return mois_suivant(pris)
    premiere = PeriodePaie.objects.order_by("mois").values_list("mois", flat=True).first()
    return premiere or timezone.localdate().replace(day=1)


def verrouiller() -> None:
    """Call it in the transaction that saves the instalments of a month, before computing them: no
    change of a loan is validated meanwhile."""
    list(Pret.objects.select_for_update().order_by("pk").values_list("pk", flat=True))


# What a month withholds.


@dataclass(frozen=True)
class RetenuePret:
    """A loan in an agent's month. Nothing is withheld when it is suspended, or when the net pay
    has nothing left. `solde`: withheld in full, with the final settlement of the agent."""

    rubrique: RubriquePaie
    pret: Pret
    avant: Decimal
    du: Decimal
    montant: Decimal
    suspendu: bool
    solde: bool = False

    @property
    def reste(self) -> Decimal:
        return self.avant - self.montant

    @property
    def reduite(self) -> bool:
        """Less than the instalment, for want of net pay (D9)."""
        return self.montant < self.du


class Prets:
    """The loans that the month starting on `mois` withholds, for every agent or those given. Those
    of the agents in `soldes` are withheld in full, suspended or not, begun or not (final settlement
    D11)."""

    def __init__(self, mois: date, agents: Iterable[int] | None = None, soldes: Iterable[int] = ()):
        self.mois = mois
        self._soldes = set(soldes)
        choix = Q() if agents is None else Q(agent_id__in=list(agents))
        self._par_agent: dict[int, list[Compte]] = defaultdict(list)
        prets = (
            Pret.objects.filter(
                choix,
                Q(premier_mois__lte=mois) | Q(agent_id__in=self._soldes),
                operation__statut=S.VALIDEE,
            )
            .select_related("banque")
            .order_by("nature", "premier_mois", "pk")
        )
        # The advances, the loans, then the banks' loans (D10, bank loan deductions D8).
        for compte in comptes(prets, avant=mois).values():
            if compte.reste:
                self._par_agent[compte.pret.agent_id].append(compte)
        self._rubriques: Mapping[str, RubriquePaie] = {}
        if self._par_agent:
            self._rubriques = {
                r.role: r
                for r in RubriquePaie.objects.ouvertes(mois).filter(
                    role__in=[nature.role for nature in NaturePret]
                )
            }

    def retenir(self, agent_id: int, net: Decimal) -> tuple[list[RetenuePret], str]:
        """What the net pay can bear, and the role without an open item when there is one."""
        retenues, solde = [], agent_id in self._soldes
        for compte in self._par_agent.get(agent_id, []):
            role = NaturePret(compte.pret.nature).role
            rubrique = self._rubriques.get(role)
            if rubrique is None:
                return [], role
            du = compte.reste if solde else compte.du(self.mois)
            montant = min(du, max(ZERO, net))
            net -= montant
            retenues.append(
                RetenuePret(
                    rubrique, compte.pret, compte.reste, du, montant,
                    self.mois in compte.suspendus and not solde, solde,
                )
            )  # fmt: skip
        return retenues, ""


# Entering.


def _montant(valeur, errors: dict) -> Decimal | None:
    if valeur in (None, ""):
        errors["montant"] = [REQUIS]
        return None
    try:
        montant = Decimal(str(valeur))
    except InvalidOperation:
        montant = Decimal("NaN")
    colonne = Pret._meta.get_field("montant")
    if not montant.is_finite():
        errors["montant"] = [CENTIMES]
    elif montant <= 0:
        errors["montant"] = [MONTANT_POSITIF]
    elif montant >= Decimal(10) ** (colonne.max_digits - colonne.decimal_places):
        errors["montant"] = [TROP_GRAND]
    elif montant != montant.quantize(Decimal("0.01")):
        errors["montant"] = [CENTIMES]
    else:
        return montant.quantize(Decimal("0.01"))
    return None


def _motif(valeur, errors: dict) -> str:
    motif = " ".join(str(valeur or "").split())
    if len(motif) < 10:
        errors["motif"] = [MOTIF_COURT]
    elif len(motif) > 255:
        errors["motif"] = [MOTIF_LONG]
    return motif


def _mois(donnees: dict, maximum: int, message: str, errors: dict) -> dict:
    """The first month, which no pay has taken yet, and the number of months (D3, D13)."""
    premier, nombre = donnees.get("premier_mois"), donnees.get("nombre_mois")
    if premier is None or premier.day != 1:
        errors["premier_mois"] = [PREMIER_JOUR]
    elif (pris := dernier_mois_pris()) is not None and premier <= pris:
        errors["premier_mois"] = [MOIS_PRIS.format(mois=du_mois(pris))]
    if nombre is None or not 1 <= nombre <= maximum:
        errors["nombre_mois"] = [message]
    return {"premier_mois": premier, "nombre_mois": nombre}


def deces_valide(agent_id: int) -> bool:
    return Sortie.objects.filter(VALIDEE, agent_id=agent_id, motif__deces=True).exists()


def empechement_bancaire(pret: Pret) -> tuple[str, str]:
    """Why a bank's loan cannot be withheld, at its entry as at its validation, with its field
    (D5, D6); ("", "") when it can."""
    if pret.cause == CausePret.DECES:
        return ("", "") if deces_valide(pret.agent_id) else ("cause", PAS_DECEDE)
    dernier = (
        CompteBancaire.objects.filter(agent_id=pret.agent_id, retire=False)
        .exclude(operation__statut=S.REJETEE)
        .order_by("-date_effet", "-pk")
        .values_list("banque_id", flat=True)
        .first()
    )
    return ("banque", MEME_BANQUE) if dernier == pret.banque_id else ("", "")


def _courrier(fichier, errors: dict) -> tuple[bytes, str, str] | None:
    """The bank's letter, checked as an agent's document is (D3)."""
    try:
        contenu, mime = lire_fichier(fichier)
    except ValidationError as error:
        errors["courrier"] = error.message_dict["fichier"]
        return None
    return contenu, mime, clean_original_name(getattr(fichier, "name", ""), mime)


def _valeurs_bancaires(pret: Pret, donnees: dict, errors: dict) -> dict:
    """The bank, the cause, the reference and the letter of a bank's loan (D2, D3). A corrected
    loan keeps its letter unless another one is sent."""
    banque, cause = donnees.get("banque"), donnees.get("cause")
    if not isinstance(banque, Banque):
        errors["banque"] = [BANQUE_REQUISE]
    elif ferme_le(banque, timezone.localdate()):
        errors["banque"] = [BANQUE_FERMEE]
    if cause not in CausePret.values:
        errors["cause"] = [CAUSE_REQUISE]
    reference = " ".join(str(donnees.get("reference") or "").split())
    if len(reference) > 50:
        errors["reference"] = [REFERENCE_LONGUE]
    pret._courrier = None
    if donnees.get("courrier"):
        pret._courrier = _courrier(donnees["courrier"], errors)
    elif not pret.courrier:
        errors["courrier"] = [COURRIER_REQUIS]
    return {"banque": banque if isinstance(banque, Banque) else None, "cause": cause or "",
            "reference": reference}  # fmt: skip


def _valeurs_pret(pret: Pret, donnees: dict) -> None:
    errors: dict[str, list[str]] = {}
    nature = donnees.get("nature")
    if nature not in NaturePret.values:
        errors["nature"] = [REQUIS]
    bancaire = nature == NaturePret.BANCAIRE
    valeurs = {
        "nature": nature,
        "montant": _montant(donnees.get("montant"), errors),
        "motif": _motif(donnees.get("motif"), errors),
        "banque": None, "cause": "", "reference": "",
    }  # fmt: skip
    if bancaire:
        valeurs |= _valeurs_bancaires(pret, donnees, errors)
    deces = bancaire and valeurs["cause"] == CausePret.DECES
    if deces:  # everything at once, with the final settlement (D5)
        valeurs |= {"premier_mois": prochain_mois(), "nombre_mois": 1}
    else:
        valeurs |= _mois(donnees, MOIS_PRET_MAX, MOIS_PRET, errors)
    if not bancaire:
        pret._courrier = None
        pret.courrier, pret.courrier_nom, pret.courrier_type, pret.courrier_taille = "", "", "", 0
    if not errors:
        for champ, valeur in valeurs.items():
            setattr(pret, champ, valeur)
        if pret.mensualite * (pret.nombre_mois - 1) >= pret.montant:
            errors["montant"] = [TROP_PETIT]
        elif bancaire and (raison := empechement_bancaire(pret))[1]:
            errors[raison[0]] = [raison[1]]
    if not deces:
        statut = (
            Agent.objects.with_statut(timezone.localdate())
            .values_list("statut", flat=True)
            .get(pk=pret.agent_id)
        )
        if statut in (StatutAgent.SORTI, StatutAgent.SANS_CONTRAT, StatutAgent.EN_VALIDATION):
            errors["agent"] = [PAS_PAYE]
    if errors:
        raise ValidationError(errors)


def _enregistrer(saisie: Pret | ChangementPret) -> None:
    """Save the row, and the bank's letter sent with it: encrypted, under a name of its own. A
    letter written for a row that is refused is removed."""
    courrier = getattr(saisie, "_courrier", None)
    if courrier is None:
        saisie.save()
        return
    contenu, mime, nom = courrier
    saisie.courrier.save("courrier", ContentFile(contenu), save=False)
    saisie.courrier_nom, saisie.courrier_type, saisie.courrier_taille = nom, mime, len(contenu)
    try:
        with transaction.atomic():
            saisie.save()
    except Exception:
        saisie.courrier.storage.delete(saisie.courrier.name)
        raise


def _valeurs_changement(changement: ChangementPret, donnees: dict) -> None:
    errors: dict[str, list[str]] = {}
    genre = donnees.get("genre")
    if genre not in G.values:
        raise ValidationError({"genre": [REQUIS]})
    valeurs = dict.fromkeys(("premier_mois", "nombre_mois", "montant", "recu_le"))
    valeurs |= {"genre": genre, "motif": _motif(donnees.get("motif"), errors)}
    if genre == G.SUSPENSION:
        valeurs |= _mois(donnees, MOIS_SUSPENSION_MAX, MOIS_SUSPENSION, errors)
    elif genre == G.REMBOURSEMENT:
        valeurs["montant"] = _montant(donnees.get("montant"), errors)
        valeurs["recu_le"] = recu_le = donnees.get("recu_le")
        if recu_le is None:
            errors["recu_le"] = [REQUIS]
        elif recu_le > timezone.localdate():
            errors["recu_le"] = [DATE_FUTURE]
    for champ, valeur in valeurs.items():
        setattr(changement, champ, valeur)
    if not errors and (raison := empechement(changement)):
        errors["montant" if genre == G.REMBOURSEMENT else "__all__"] = [raison]
    if errors:
        raise ValidationError(errors)


def empechement(changement: ChangementPret) -> str:
    """Why a change makes no sense now, at its entry as at its validation (D14)."""
    compte = comptes([changement.pret])[changement.pret_id]
    if not compte.reste:
        return DEJA_SOLDE
    if changement.genre == G.REMBOURSEMENT and changement.montant > compte.reste:
        return TROP_REMBOURSE.format(reste=f"{compte.reste:.2f}".replace(".", ","))
    if changement.genre == G.SUSPENSION:
        pris = dernier_mois_pris()
        if pris is not None and mois_couverts(changement)[-1] <= pris:
            return SUSPENSION_PASSEE
    return ""


def _creer(saisie: Pret | ChangementPret, type_operation: str, agent: Agent, auteur) -> None:
    """Once its values are checked: the operation, the row, then its submission."""
    operation = Operation.objects.create(
        type_operation=type_operation, agent=agent, auteur=auteur, cree_par=auteur,
        modifie_par=auteur,
    )  # fmt: skip
    saisie.operation = operation
    saisie.cree_par = saisie.modifie_par = auteur
    _enregistrer(saisie)
    saisie.operation = services.soumettre(operation, auteur)


@transaction.atomic
def saisir(agent: Agent, donnees: dict, auteur) -> Pret:
    pret = Pret(agent=agent)
    _valeurs_pret(pret, donnees)
    _creer(pret, TypeOperation.PRET, agent, auteur)
    return pret


def ouvert(pret: Pret) -> ChangementPret | None:
    """The change that waits or is rejected, at most one per loan (D13)."""
    return (
        ChangementPret.objects.filter(pret=pret, retire=False)
        .exclude(operation__statut=S.VALIDEE)
        .select_related("operation")
        .first()
    )


@transaction.atomic
def changer(pret: Pret, donnees: dict, auteur) -> ChangementPret:
    pret = (
        Pret.objects.select_for_update(of=("self",))
        .select_related("operation", "agent")
        .get(pk=pret.pk)
    )
    if pret.operation.statut != S.VALIDEE:
        raise ValidationError(PAS_VALIDE)
    if (autre := ouvert(pret)) is not None:
        raise ValidationError(SAISIE_OUVERTE[autre.operation.statut in EN_COURS])
    changement = ChangementPret(pret=pret)
    _valeurs_changement(changement, donnees)
    _creer(changement, TypeOperation.CHANGEMENT_PRET, pret.agent, auteur)
    return changement


def _rejetee(saisie: Pret | ChangementPret) -> Pret | ChangementPret:
    """The row under the lock of its operation, when it is still a rejected entry."""
    operation = Operation.objects.select_for_update().get(pk=saisie.operation_id)
    saisie = type(saisie).objects.get(pk=saisie.pk)
    saisie.operation = operation
    if saisie.retire or operation.statut != S.REJETEE:
        raise ValidationError(PAS_REJETE)
    return saisie


@transaction.atomic
def corriger(saisie: Pret | ChangementPret, donnees: dict, auteur) -> Pret | ChangementPret:
    """Correct a rejected entry and submit it again. Whoever corrects it becomes its author, and
    cannot validate it (D5)."""
    saisie = _rejetee(saisie)
    if isinstance(saisie, Pret):
        _valeurs_pret(saisie, donnees)
    else:
        _valeurs_changement(saisie, donnees)
    saisie.modifie_par = auteur
    _enregistrer(saisie)
    operation = saisie.operation
    if operation.auteur_id != auteur.pk:
        operation.auteur = operation.modifie_par = auteur
        operation.save(update_fields=["auteur"])
    saisie.operation = services.soumettre(operation, auteur)
    return saisie


@transaction.atomic
def retirer(saisie: Pret | ChangementPret, auteur) -> None:
    saisie = _rejetee(saisie)
    saisie.retire = True
    saisie.modifie_par = auteur
    saisie.save(update_fields=["retire"])


# The circuit.


def verifier_pret(operation: Operation) -> list[str]:
    """What stops a loan or a change at its submission, validation and approval (D14)."""
    if operation.type_operation not in PRETS:
        return []
    if operation.type_operation == TypeOperation.PRET:
        pret = operation.pret
        if pret.retire:
            return [PRET_RETIRE]
        return [raison] if pret.bancaire and (raison := empechement_bancaire(pret)[1]) else []
    changement = operation.changement_pret
    if changement.retire:
        return [PRET_RETIRE]
    if connection.in_atomic_block:  # a decision, not the page that lists it
        Pret.objects.select_for_update().get(pk=changement.pret_id)
    raison = empechement(changement)
    return [raison] if raison else []


def decrire(pret: Pret) -> dict:
    return {
        "nature": pret.nature,
        "nature_libelle": pret.get_nature_display(),
        "montant": f"{pret.montant:.2f}",
        "premier_mois": pret.premier_mois,
        "nombre_mois": pret.nombre_mois,
        "mensualite": f"{pret.mensualite:.2f}",
        "motif": pret.motif,
        "banque": pret.banque_id,
        "banque_libelle": f"{pret.banque.code} — {pret.banque.nom}" if pret.banque_id else None,
        "cause": pret.cause or None,
        "cause_libelle": pret.get_cause_display() if pret.cause else None,
        "reference": pret.reference,
        "courrier": pret.courrier_nom or None,
    }


def decrire_changement(changement: ChangementPret) -> dict:
    return {
        "genre": changement.genre,
        "genre_libelle": changement.get_genre_display(),
        "premier_mois": changement.premier_mois,
        "nombre_mois": changement.nombre_mois,
        "montant": None if changement.montant is None else f"{changement.montant:.2f}",
        "recu_le": changement.recu_le,
        "motif": changement.motif,
    }


def derniers_nets(agents: Iterable[int]) -> dict[int, dict]:
    """By agent, the net pay of their last payslip: what a loan should be judged on (D6)."""
    bulletins = (
        BulletinPaie.objects.filter(
            agent_id__in=list(agents),
            cloture__remplace=False,
            cloture__operation__statut__in=STATUTS_RETENUS,
        )
        .order_by("agent_id", "-cloture__periode__mois")
        .distinct("agent_id")
        .values_list("agent_id", "net", "cloture__periode__mois")
    )
    return {agent: {"net": f"{net:.2f}", "mois": f"{mois:%Y-%m}"} for agent, net, mois in bulletins}


def pour_validations(operations: Iterable[Operation]) -> dict[int, dict]:
    """By operation, what « Validations » shows to whoever opens Paie (D6, D19)."""
    saisies = [op for op in operations if op.type_operation in PRETS]
    if not saisies:
        return {}
    des_prets = {
        op.pk: op.pret if op.type_operation == TypeOperation.PRET else op.changement_pret.pret
        for op in saisies
    }
    lus, nets = comptes(des_prets.values()), derniers_nets(p.agent_id for p in des_prets.values())
    return {
        op.pk: {
            **decrire(des_prets[op.pk]),
            "pret": des_prets[op.pk].pk,
            "reste": f"{lus[des_prets[op.pk].pk].reste:.2f}",
            "dernier_net": nets.get(des_prets[op.pk].agent_id),
            "changement": decrire_changement(op.changement_pret)
            if op.type_operation == TypeOperation.CHANGEMENT_PRET
            else None,
        }
        for op in saisies
    }


def changements_prefetch() -> Prefetch:
    return Prefetch(
        "changements",
        ChangementPret.objects.filter(retire=False)
        .select_related("operation__auteur__agent")
        .prefetch_related("operation__decisions"),
    )
