"""The monthly statement for pay: the absences (days of absence for pay D7 to D13, ADM-07) and
the overtime (overtime D15, D16, ADM-10).

A submission stores the month's days and minutes and the corrections of the months already
validated, then goes through the validation circuit. What the stored lines give for a month,
corrections included, is what pay has received: a difference with today's count is sent once, in
the next statement.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.validations import services
from apps.validations.models import EN_COURS, Operation, StatutOperation, TypeOperation

from . import heures_sup
from .jours_paie import EFFETS, Compte, decompte, fin_du_mois, mois_suivant, unites_au
from .models import LigneHeures, LigneReleve, ReleveAbsences

S = StatutOperation
VERROU = 0x53795248_0505  # pg_advisory_xact_lock key: "SyRH" + 5.5
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre")  # fmt: skip

MOIS_FUTUR = "Ce mois n'a pas encore commencé : son relevé ne peut pas être soumis."
EN_ATTENTE = "Le relevé {mois} attend sa validation."
DEJA_VALIDE = "Le relevé de ce mois est déjà transmis à la paie."
AVANT_PREMIER = "Ce mois précède le premier relevé transmis à la paie."
HORS_ORDRE = "Le prochain relevé à soumettre est celui {mois}."
REJETE = "Ce relevé rejeté est conservé : soumettez le mois depuis « Relevé pour la paie »."


def du_mois(mois: date) -> str:
    """« de mai 2025 », « d'avril 2025 »."""
    nom = MOIS[mois.month - 1]
    return f"{"d'" if nom[0] in 'ao' else 'de '}{nom} {mois.year}"


@dataclass
class Ligne:
    """An agent's days of one effect, computed or read from a statement."""

    agent_id: int
    mois: date
    effet_paie: str
    jours: int
    calendaires: int
    unite_id: int | None = None
    absences: list[dict] = field(default_factory=list)


@dataclass
class Heures:
    """An agent's minutes of one overtime band, computed or read from a statement."""

    agent_id: int
    mois: date
    tranche: str
    minutes: int
    unite_id: int | None = None


# The day labourers' statement (day labourers D12) follows the same months: these take its model.


def releve_de(mois: date, modele=ReleveAbsences):
    """The month's current statement, rejected or not."""
    return (
        modele.objects.filter(mois=mois, remplace=False)
        .select_related("operation__auteur__agent")
        .first()
    )


def valides(modele=ReleveAbsences):
    return modele.objects.filter(operation__statut=S.VALIDEE)


def blocage(mois: date, modele=ReleveAbsences) -> str:
    """Why the month cannot be submitted now; empty when it can (D10)."""
    if mois > timezone.localdate():
        return MOIS_FUTUR
    attente = modele.objects.filter(operation__statut__in=EN_COURS).first()
    if attente is not None:
        return EN_ATTENTE.format(mois=du_mois(attente.mois))
    transmis = sorted(valides(modele).values_list("mois", flat=True))
    if not transmis or mois == mois_suivant(transmis[-1]):
        return ""
    if mois in transmis:
        return DEJA_VALIDE
    if mois < transmis[0]:
        return AVANT_PREMIER
    return HORS_ORDRE.format(mois=du_mois(mois_suivant(transmis[-1])))


def _lignes(mois: date, agents: dict[int, dict[str, Compte]]) -> list[Ligne]:
    unites = unites_au(agents, fin_du_mois(mois))
    return [
        Ligne(agent_id, mois, effet, compte.jours, compte.calendaires, unites.get(agent_id),
              compte.absences)
        for agent_id, comptes in agents.items()
        for effet, compte in comptes.items()
    ]  # fmt: skip


def lignes_du_mois(mois: date) -> list[Ligne]:
    return _lignes(mois, decompte(mois, mois)[mois])


def corrections(mois: date) -> list[Ligne]:
    """D12: what today's count of the validated months before `mois` adds to or takes from
    what their statements gave."""
    transmis = sorted(valides().filter(mois__lt=mois).values_list("mois", flat=True))
    if not transmis:
        return []
    donne: dict[date, dict[tuple[int, str], tuple[int, int]]] = defaultdict(dict)
    sommes = (
        LigneReleve.objects.filter(releve__operation__statut=S.VALIDEE)
        .order_by()
        .values("mois", "agent_id", "effet_paie")
        .annotate(j=Sum("jours"), c=Sum("calendaires"))
    )
    for s in sommes:
        donne[s["mois"]][s["agent_id"], s["effet_paie"]] = (s["j"], s["c"])
    actuel = decompte(transmis[0], transmis[-1])
    resultat = []
    for m in transmis:
        ecarts: dict[int, dict[str, Compte]] = {}
        cles = set(donne[m]) | {(a, e) for a, comptes in actuel[m].items() for e in comptes}
        for agent_id, effet in sorted(cles, key=lambda c: (c[0], EFFETS.index(c[1]))):
            compte = actuel[m].get(agent_id, {}).get(effet, Compte())
            jours, calendaires = donne[m].get((agent_id, effet), (0, 0))
            ecart = (compte.jours - jours, compte.calendaires - calendaires)
            if ecart != (0, 0):
                ecarts.setdefault(agent_id, {})[effet] = Compte(*ecart, compte.absences)
        resultat += _lignes(m, ecarts)
    return resultat


def _heures(mois: date, minutes: dict[tuple[int, str], int]) -> list[Heures]:
    unites = unites_au((agent_id for agent_id, _ in minutes), fin_du_mois(mois))
    return [
        Heures(agent_id, mois, tranche, n, unites.get(agent_id))
        for (agent_id, tranche), n in sorted(minutes.items())
        if n
    ]


def heures_du_mois(mois: date) -> list[Heures]:
    return _heures(mois, heures_sup.decompte(mois, mois)[mois])


def corrections_heures(mois: date) -> list[Heures]:
    """Overtime D16: as corrections(), in minutes. A month validated before phase 5.6 gave no
    overtime, so its hours come in full."""
    transmis = sorted(valides().filter(mois__lt=mois).values_list("mois", flat=True))
    if not transmis:
        return []
    ecarts = heures_sup.decompte(transmis[0], transmis[-1])
    sommes = (
        LigneHeures.objects.filter(releve__operation__statut=S.VALIDEE)
        .order_by()
        .values_list("mois", "agent_id", "tranche")
        .annotate(Sum("minutes"))
    )
    for m, agent_id, tranche, donne in sommes:
        ecarts[m][agent_id, tranche] -= donne
    return [ligne for m in transmis for ligne in _heures(m, ecarts[m])]


def ouvrir(mois: date, auteur, type_operation: str, verrou: int, modele=ReleveAbsences):
    """The month's new statement, still without lines, in the submission's transaction: submissions
    run one at a time, and the rejected statement is marked replaced (D9, D10)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [verrou])
    motif = blocage(mois, modele)
    if motif:
        raise ValidationError(motif)
    rejete = releve_de(mois, modele)
    if rejete is not None:
        rejete.remplace = True
        rejete.modifie_par = auteur
        rejete.save(update_fields=["remplace"])
    qui = {"cree_par": auteur, "modifie_par": auteur}
    operation = Operation.objects.create(type_operation=type_operation, auteur=auteur, **qui)
    return modele.objects.create(mois=mois, operation=operation, **qui)


@transaction.atomic
def soumettre(mois: date, auteur) -> ReleveAbsences:
    """D7 to D10: freeze the month's days, overtime and corrections, and send them to the author's
    superior."""
    releve = ouvrir(mois, auteur, TypeOperation.RELEVE_ABSENCES, VERROU)
    qui = {"cree_par": auteur, "modifie_par": auteur}
    for ligne in (*lignes_du_mois(mois), *corrections(mois)):
        LigneReleve.objects.create(releve=releve, **vars(ligne), **qui)
    for heures in (*heures_du_mois(mois), *corrections_heures(mois)):
        LigneHeures.objects.create(releve=releve, **vars(heures), **qui)
    releve.operation = services.soumettre(releve.operation, auteur)
    return releve


def verifier_releve(operation: Operation) -> list[str]:
    """A rejected statement is never resubmitted itself (D9)."""
    if operation.type_operation != TypeOperation.RELEVE_ABSENCES:
        return []
    return [REJETE] if operation.statut == S.REJETEE else []
