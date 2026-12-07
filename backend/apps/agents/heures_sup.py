"""Overtime: the split by band, the monthly ceiling, and recording entries (overtime D1 to D13,
ADM-09, ADM-10).

Each minute belongs to one band: public holiday, else Sunday, else night, else working day. The
night period and the holidays are those open on the minute's own day, so the split is computed
each time and never stored on the entry.
"""

import hashlib
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.referentiels.models import (
    Cle,
    JourFerie,
    Parametre,
    ParametreManquant,
    TrancheHeures,
    TypeDocument,
)
from apps.validations import services
from apps.validations.models import EN_COURS, MODIFIABLES, Operation, StatutOperation, TypeOperation
from apps.validations.serializers import nom_agent

from .documents import create_document
from .jours_paie import fin_du_mois, mois_suivant
from .models import Agent, Document, HeuresSup, StatutAbsence

CODE_AUTORISATION = "AHS"  # the seeded type « Autorisation d'heures supplémentaires » (D9)
TYPE_ABSENT = (
    "Le type de pièce « Autorisation d'heures supplémentaires » (code AHS) n'est pas ouvert : "
    "demandez-le à un gestionnaire des référentiels."
)
NUIT_ABSENTE = "Les heures de la nuit ne sont pas paramétrées au {jour:%d/%m/%Y}."
AU_DELA = "Au-delà du plafond mensuel : {total} sur {plafond}."
DATE_REQUISE = "Indiquez la date de l'autorisation."
NOM_REQUIS = "Indiquez qui a autorisé ce travail."
PIECE_REQUISE = "Joignez l'autorisation signée."
PAS_VALIDEES = "Seules des heures validées s'annulent."
MOTIF_REQUIS = "Indiquez le motif de l'annulation."

# Minutes per month (its first day) and band.
Repartition = dict[tuple[date, str], int]


def duree_libelle(minutes: int) -> str:
    """« 7 h », « 7 h 30 »."""
    heures, reste = divmod(minutes, 60)
    return f"{heures} h {reste:02d}" if reste else f"{heures} h"


class Calendrier:
    """The holidays and night periods over some days, read once to split many entries."""

    def __init__(self, debut: date, fin: date):
        self.feries = JourFerie.objects.dates(debut, fin)
        self.nuits = list(
            Parametre.objects.filter(
                Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=debut),
                cle__in=(Cle.NUIT_DEBUT, Cle.NUIT_FIN),
                date_ouverture__lte=fin,
            )
        )

    @classmethod
    def pour(cls, rows: Iterable[HeuresSup]) -> "Calendrier":
        jours = [row.date for row in rows] or [timezone.localdate()]
        return cls(min(jours), max(jours) + timedelta(days=1))

    def heure(self, cle: str, jour: date) -> int:
        for p in self.nuits:
            ouvert = p.date_ouverture <= jour and (
                p.date_fermeture is None or jour < p.date_fermeture
            )
            if p.cle == cle and ouvert:
                return p.valeur
        raise ParametreManquant(NUIT_ABSENTE.format(jour=jour))

    def repartir(self, debut: datetime, fin: datetime) -> Repartition:
        """D2, D6: the minutes from debut to fin, per month and band."""
        resultat: Repartition = defaultdict(int)
        while debut < fin:
            jour = debut.date()
            minuit = datetime.combine(jour + timedelta(days=1), time())
            if jour in self.feries:
                tranche, limite = TrancheHeures.FERIE, minuit
            elif jour.weekday() == 6:
                tranche, limite = TrancheHeures.REPOS, minuit
            else:
                matin = datetime.combine(jour, time(self.heure(Cle.NUIT_FIN, jour)))
                soir = datetime.combine(jour, time(self.heure(Cle.NUIT_DEBUT, jour)))
                if debut < matin:
                    tranche, limite = TrancheHeures.NUIT, matin
                elif debut < soir:
                    tranche, limite = TrancheHeures.JOUR, soir
                else:
                    tranche, limite = TrancheHeures.NUIT, minuit
            jusqu_a = min(limite, fin)
            resultat[jour.replace(day=1), tranche.value] += int(
                (jusqu_a - debut).total_seconds() // 60
            )
            debut = jusqu_a
        return dict(resultat)

    def tranches(self, row: HeuresSup) -> dict[str, int]:
        """The minutes of each band, whatever the month, in display order."""
        totaux = dict.fromkeys(TrancheHeures.values, 0)
        for (_, tranche), minutes in self.repartir(row.debut, row.fin).items():
            totaux[tranche] += minutes
        return totaux


def decompte(premier: date, dernier: date) -> dict[date, dict[tuple[int, str], int]]:
    """D15: the validated minutes per month, agent and band, from `premier` to `dernier`, two
    first days of a month. The night of a month's last day is split with the next."""
    rows = list(
        HeuresSup.objects.filter(
            date__gte=premier - timedelta(days=1),
            date__lte=fin_du_mois(dernier),
            operation__statut=StatutOperation.VALIDEE,
            date_annulation__isnull=True,
        )
    )
    resultat: dict[date, dict[tuple[int, str], int]] = defaultdict(lambda: defaultdict(int))
    calendrier = Calendrier.pour(rows)
    for row in rows:
        for (mois, tranche), minutes in calendrier.repartir(row.debut, row.fin).items():
            if premier <= mois <= dernier:
                resultat[mois][row.agent_id, tranche] += minutes
    return resultat


def minutes_dans_mois(row: HeuresSup, mois: date) -> int:
    """The minutes of an entry that fall in a month; it may end in the next one."""
    debut = max(row.debut, datetime.combine(mois, time()))
    fin = min(row.fin, datetime.combine(mois_suivant(mois), time()))
    return max(0, int((fin - debut).total_seconds() // 60))


def rows_du_mois(mois: date):
    """The entries with time in a month: those starting in it, or the day before it."""
    return HeuresSup.objects.filter(
        date__gte=mois - timedelta(days=1), date__lte=fin_du_mois(mois)
    ).filter(date_annulation__isnull=True)


def total_du_mois(agent_id: int, mois: date, statuts, exclure: int | None = None) -> int:
    rows = rows_du_mois(mois).filter(agent_id=agent_id, operation__statut__in=statuts)
    return sum(minutes_dans_mois(row, mois) for row in rows.exclude(pk=exclure))


def plafond(mois: date) -> int | None:
    """D5: the ceiling in hours open on the month's first day; None without one."""
    try:
        return Parametre.valeur_au(Cle.PLAFOND_HEURES_SUP, mois)
    except ParametreManquant:
        return None


def au_dela(row: HeuresSup) -> str:
    """D11: why an entry needs the Direction RH, or "": with it, the agent's validated and
    pending hours of a month it touches pass the ceiling."""
    raisons = []
    for mois in sorted({row.date.replace(day=1), row.fin.date().replace(day=1)}):
        limite, minutes = plafond(mois), minutes_dans_mois(row, mois)
        if limite is None or not minutes:
            continue
        total = minutes + total_du_mois(
            row.agent_id, mois, (*EN_COURS, StatutOperation.VALIDEE), exclure=row.pk
        )
        if total > limite * 60:
            raisons.append(AU_DELA.format(total=duree_libelle(total), plafond=f"{limite} h"))
    return " ".join(raisons)


def approbation_heures(operation: Operation) -> str:
    if operation.type_operation != TypeOperation.HEURES_SUP:
        return ""
    return au_dela(operation.heures_sup)


def verifier_autorisation(row: HeuresSup, piece: bool) -> dict[str, list[str]]:
    """D9: what the authorisation still lacks, by field."""
    errors = {}
    if not row.date_autorisation:
        errors["date_autorisation"] = [DATE_REQUISE]
    if not row.autorise_par:
        errors["autorise_par"] = [NOM_REQUIS]
    if not piece:
        errors["fichier"] = [PIECE_REQUISE]
    return errors


def verifier_heures(operation: Operation) -> list[str]:
    """Why an operation cannot move on: an incomplete authorisation, or, for a draft or
    rejected entry, whose time was free meanwhile, the checks of D7 and D8. An absence sent
    again meets the overtime entered since (D8)."""
    errors: dict[str, list[str]] = {}
    if operation.type_operation == TypeOperation.HEURES_SUP:
        row = operation.heures_sup
        piece = row.document_id is not None and not row.document.retire
        errors = verifier_autorisation(row, piece)
        if operation.statut in MODIFIABLES:
            row.check_agent(errors)
    elif operation.type_operation == TypeOperation.ABSENCE and operation.statut in MODIFIABLES:
        for absence in operation.absences.all():
            absence.check_heures_sup(errors)
    return [message for messages in errors.values() for message in messages]


def type_autorisation() -> TypeDocument:
    type_ = TypeDocument.objects.ouvertes(timezone.localdate()).filter(code=CODE_AUTORISATION)
    if not type_:
        raise ValidationError({"fichier": [TYPE_ABSENT]})
    return type_[0]


def deposer(agent: Agent, fichier, jour: date | None, auteur) -> tuple[Document, bool]:
    """The signed authorisation in the agent's file, and whether it is new: one document may
    authorise several days of work, so a copy already there is used again."""
    type_ = type_autorisation()
    fichier.seek(0)
    empreinte = hashlib.sha256(fichier.read()).hexdigest()
    existant = Document.objects.filter(
        agent=agent, type_document=type_, empreinte=empreinte, retire=False
    ).first()
    if existant is not None:
        return existant, False
    return create_document(agent, type_, fichier, date_document=jour, auteur=auteur), True


class AgentsRefuses(Exception):
    """Some agents are refused: nothing is saved (D13)."""

    def __init__(self, agents: list[dict]):
        super().__init__("agents refusés")
        self.agents = agents


def _joindre_et_soumettre(rows: list[HeuresSup], fichier, auteur) -> None:
    deposes: list[Document] = []
    try:
        with transaction.atomic():
            for row in rows:
                row.document, nouveau = deposer(row.agent, fichier, row.date_autorisation, auteur)
                if nouveau:
                    deposes.append(row.document)
                row.save(update_fields=["document"])
            for row in rows:
                row.operation = services.soumettre(row.operation, auteur)
    except BaseException:
        # No row, so no file.
        for document in deposes:
            document.fichier.storage.delete(document.fichier.name)
        raise


@transaction.atomic
def enregistrer(agents: list[Agent], data: dict, fichier, auteur) -> list[HeuresSup]:
    """D13: the same work for several agents, each with an entry and a copy of the document,
    saved and submitted together, or none."""
    modele = HeuresSup(**data)
    errors = verifier_autorisation(modele, fichier is not None)
    modele.check_saisie(errors)
    if errors:
        raise ValidationError(errors)
    # One entry at a time per agent, for the overlap and the ceiling.
    list(Agent.objects.select_for_update().filter(pk__in=[a.pk for a in agents]).order_by("pk"))
    rows, refus = [], []
    qui = {"cree_par": auteur, "modifie_par": auteur}
    for agent in agents:
        row = HeuresSup(agent=agent, **data, **qui)
        try:
            with transaction.atomic():
                row.full_clean(exclude=["operation"])
                row.operation = Operation.objects.create(
                    type_operation=TypeOperation.HEURES_SUP, agent=agent, auteur=auteur, **qui
                )
                row.save()
                rows.append(row)
        except ValidationError as error:
            refus.append({"agent": agent.pk, "nom": nom_agent(agent),
                          "erreurs": list(dict.fromkeys(error.messages))})  # fmt: skip
    if refus:
        raise AgentsRefuses(refus)
    _joindre_et_soumettre(rows, fichier, auteur)
    return rows


@transaction.atomic
def corriger(row: HeuresSup, data: dict, fichier, auteur) -> HeuresSup:
    """D10: a draft or rejected entry changes; a new document replaces the old one."""
    for name, value in data.items():
        setattr(row, name, value)
    row.modifie_par = auteur
    row.full_clean()
    row.save()
    if fichier is not None:
        row.document, _ = deposer(row.agent, fichier, row.date_autorisation, auteur)
        row.save(update_fields=["document"])
    return row


@transaction.atomic
def annuler(row: HeuresSup, motif: str, auteur) -> HeuresSup:
    """D10: validated hours are cancelled with a reason; the next statement takes them back."""
    row = (
        HeuresSup.objects.select_for_update(of=("self",)).select_related("operation").get(pk=row.pk)
    )
    if row.statut != StatutAbsence.VALIDEE:
        raise ValidationError({"non_field_errors": [PAS_VALIDEES]})
    motif = (motif or "").strip()
    if not motif:
        raise ValidationError({"motif_annulation": [MOTIF_REQUIS]})
    row.date_annulation = timezone.now()
    row.motif_annulation = motif
    row.annule_par = auteur
    row.modifie_par = auteur
    row.save(update_fields=["date_annulation", "motif_annulation", "annule_par"])
    return row
