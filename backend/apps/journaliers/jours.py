"""The days worked and the month's statement for pay (day labourers D9 to D14, ADM-21, ADM-22).

What the lines of the validated statements give for a month, corrections included, is what pay
has received. A difference with the days ticked today goes once, into the next statement.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.agents import releves
from apps.agents.jours_paie import fin_du_mois
from apps.referentiels.models import fr
from apps.validations import services as circuit
from apps.validations.models import Operation, StatutOperation, TypeOperation

from .models import Engagement, JourPreste, LigneJournalier, ReleveJournaliers
from .services import registre

VERROU = 0x53795248_0509  # pg_advisory_xact_lock key: "SyRH" + 5.9
JOUR_FUTUR = "Le {jour} n'est pas encore passé."
HORS_ENGAGEMENT = "Le {jour} n'est pas dans un engagement validé."
DEPUIS_CONTRAT = "Le {jour} est couvert par son contrat d'agent, qui commence le {debut}."
REJETE = "Ce relevé rejeté est conservé : soumettez le mois depuis « Jours prestés »."


def dernier_ouvert(engagement: Engagement) -> date:
    """D9, D16: the last day that can be ticked. An early end awaiting validation already closes
    the days after it, so that its validation cannot meet a day worked since. `engagement` comes
    from complets()."""
    jours = [engagement.fin_certaine, timezone.localdate()]
    if engagement.contrat:
        jours.append(engagement.contrat - timedelta(days=1))
    return min(jours)


def refus(engagements: list[Engagement], jour: date) -> str:
    """Why a day cannot be ticked."""
    if jour > timezone.localdate():
        return JOUR_FUTUR.format(jour=fr(jour))
    contrat = engagements[0].contrat if engagements else None
    if contrat and jour >= contrat:
        return DEPUIS_CONTRAT.format(jour=fr(jour), debut=fr(contrat))
    return HORS_ENGAGEMENT.format(jour=fr(jour))


@transaction.atomic
def enregistrer(changements: dict[int, dict[date, bool]], auteur) -> dict[int, list[str]]:
    """D9, D10: tick and untick days, by day labourer; all of them, or none when one is refused.
    Returns the refusals."""
    erreurs: dict[int, list[str]] = defaultdict(list)
    for journalier_id in sorted(changements):
        registre.verrouiller(journalier_id)
        engagements = list(Engagement.objects.filter(journalier=journalier_id).valides().complets())
        existants: dict[date, list[JourPreste]] = defaultdict(list)
        rows = JourPreste.objects.filter(
            engagement__journalier=journalier_id, jour__in=changements[journalier_id]
        )
        for row in rows:
            existants[row.jour].append(row)
        for jour, preste in sorted(changements[journalier_id].items()):
            rangees = existants[jour]
            if any(row.preste for row in rangees) == preste:
                continue  # already so
            if not preste:
                cible = next(row for row in rangees if row.preste)
            else:
                engagement = next(
                    (e for e in engagements if e.date_debut <= jour <= dernier_ouvert(e)), None
                )
                if engagement is None:
                    erreurs[journalier_id].append(refus(engagements, jour))
                    continue
                cible = next(
                    (row for row in rangees if row.engagement_id == engagement.pk),
                    JourPreste(engagement=engagement, jour=jour, cree_par=auteur),
                )
            cible.preste = preste
            cible.modifie_par = auteur
            cible.save()
    if erreurs:
        transaction.set_rollback(True)
    return dict(erreurs)


@dataclass
class Ligne:
    """The days of one engagement for one month, computed or read from a statement."""

    engagement_id: int
    mois: date
    nom: str
    service: str
    tache: str
    jours: int
    taux: Decimal
    montant: Decimal


def _lignes(comptes: dict[tuple[date, int], int]) -> list[Ligne]:
    """The non-zero counts, by month and engagement, sorted by name."""
    engagements = Engagement.objects.select_related("journalier", "unite").in_bulk(
        {pk for _, pk in comptes}
    )
    lignes = [
        Ligne(e.pk, mois, str(e.journalier), e.unite.nom, e.tache, jours, e.taux, jours * e.taux)
        for (mois, pk), jours in comptes.items()
        if jours and (e := engagements[pk])
    ]
    return sorted(lignes, key=lambda li: (li.mois, li.nom, li.engagement_id))


def decompte(debut: date, fin: date) -> dict[tuple[date, int], int]:
    """The days ticked, by month and engagement."""
    rows = (
        JourPreste.objects.filter(preste=True, jour__range=(debut, fin))
        .order_by()
        .annotate(mois=TruncMonth("jour"))
        .values_list("mois", "engagement")
        .annotate(n=Count("pk"))
    )
    return defaultdict(int, {(mois, engagement): n for mois, engagement, n in rows})


def lignes_du_mois(mois: date) -> list[Ligne]:
    return _lignes(decompte(mois, fin_du_mois(mois)))


def corrections(mois: date) -> list[Ligne]:
    """D13: what today's days of the validated months before `mois` add to or take from what
    their statements gave."""
    transmis = sorted(
        releves.valides(ReleveJournaliers).filter(mois__lt=mois).values_list("mois", flat=True)
    )
    if not transmis:
        return []
    ecarts = decompte(transmis[0], fin_du_mois(transmis[-1]))
    donnes = (
        LigneJournalier.objects.filter(releve__operation__statut=StatutOperation.VALIDEE)
        .order_by()
        .values_list("mois", "engagement")
        .annotate(Sum("jours"))
    )
    for m, engagement, jours in donnes:
        ecarts[m, engagement] -= jours
    return _lignes(ecarts)


@transaction.atomic
def soumettre(mois: date, auteur) -> ReleveJournaliers:
    """D11, D12: freeze the month's days and the corrections, and send them to the author's
    superior."""
    releve = releves.ouvrir(
        mois, auteur, TypeOperation.RELEVE_JOURNALIERS, VERROU, ReleveJournaliers
    )
    for ligne in (*lignes_du_mois(mois), *corrections(mois)):
        LigneJournalier.objects.create(
            releve=releve, **vars(ligne), cree_par=auteur, modifie_par=auteur
        )
    releve.operation = circuit.soumettre(releve.operation, auteur)
    return releve


def verifier_releve(operation: Operation) -> list[str]:
    """A rejected statement is never resubmitted itself (D12)."""
    if operation.type_operation != TypeOperation.RELEVE_JOURNALIERS:
        return []
    return [REJETE] if operation.statut == StatutOperation.REJETEE else []


def releve_du_mois(mois: date) -> dict:
    """The frozen lines of a submitted or validated month, else today's."""
    releve = releves.releve_de(mois, ReleveJournaliers)
    blocage = releves.blocage(mois, ReleveJournaliers)
    fige = releve is not None and releve.operation.statut != StatutOperation.REJETEE
    if fige:
        lignes = list(releve.lignes.all())
    else:
        lignes = [*lignes_du_mois(mois), *([] if blocage else corrections(mois))]
    return {"releve": releve, "blocage": blocage, "fige": fige, "lignes": lignes}


def grille(mois: date) -> list[dict]:
    """D9: the day labourers with a validated engagement in the month, their days worked and, for
    each engagement, the days open to ticking (`au` before `du` when none is)."""
    fin = fin_du_mois(mois)
    engagements = (
        Engagement.objects.valides()
        .complets()
        .filter(date_debut__lte=fin, fin__gte=mois)
        .select_related("journalier", "unite")
        .order_by("journalier__nom", "journalier__postnom", "journalier__prenom", "journalier",
                  "date_debut")
    )  # fmt: skip
    jours = defaultdict(list)
    for engagement, jour in JourPreste.objects.filter(
        preste=True, jour__range=(mois, fin)
    ).values_list("engagement", "jour"):
        jours[engagement].append(jour)
    rangees: dict[int, dict] = {}
    for e in engagements:
        # Hired before the month, or since its first day with nothing worked.
        if e.contrat and e.contrat <= max(mois, e.date_debut) and not jours[e.pk]:
            continue
        rangee = rangees.setdefault(
            e.journalier_id, {"id": e.journalier_id, "nom": str(e.journalier), "engagements": []}
        )
        rangee["engagements"].append({
            "id": e.pk,
            "tache": e.tache,
            "unite_nom": e.unite.nom,
            "taux": str(e.taux),
            "debut": e.date_debut,
            "fin": e.fin,
            "du": max(e.date_debut, mois),
            "au": min(dernier_ouvert(e), fin),
            "jours": jours[e.pk],
        })  # fmt: skip
    return list(rangees.values())


def classeur(mois: date, lignes: list) -> bytes:
    """D14: the statement as an .xlsx."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Journaliers"
    ws.append([f"Journaliers du {fr(mois)} au {fr(fin_du_mois(mois))}, en USD"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Journalier", "Service", "Tâche", "Mois concerné", "Jours", "Taux journalier",
               "Montant"])  # fmt: skip
    for li in lignes:
        ws.append([li.nom, li.service, li.tache, li.mois, li.jours, li.taux, li.montant])
    ws.append(["Total", None, None, None, sum(li.jours for li in lignes), None,
               sum((li.montant for li in lignes), Decimal(0))])  # fmt: skip
    for row in ws.iter_rows(min_row=3):
        row[3].number_format = "MM/YYYY"
        row[5].number_format = row[6].number_format = "#,##0.00"
    for row in (2, ws.max_row):
        for cell in ws[row]:
            cell.font = Font(bold=True)
    for index, largeur in enumerate([34, 36, 34, 14, 8, 16, 16], start=1):
        ws.column_dimensions[get_column_letter(index)].width = largeur
    ws.freeze_panes = "A3"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
