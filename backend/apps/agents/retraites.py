"""The retirement forecast: the agents in service by the year of their forecast last day
(retirement forecast D7 to D15, CAR-14, CAR-15). Computed on each request, never stored.
"""

from datetime import date
from io import BytesIO

from django.db.models import Prefetch
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from rest_framework import serializers

from apps.referentiels.models import UniteOrganisationnelle, fr

from .durees import EN_RETARD, Motif, Retraite, Seuils, retraite_prevue
from .models import Affectation, Agent, Contrat, Suspension
from .recherche import sous_unites

HORIZON_MAX = 15

MARQUES = {EN_RETARD: "En retard", "3": "Dans 3 mois", "6": "Dans 6 mois", "12": "Dans 12 mois"}


class RetraitesSerializer(serializers.Serializer):
    """The query parameters of /api/agents/retraites/ (D11), refused in French."""

    horizon = serializers.IntegerField(min_value=1, max_value=HORIZON_MAX, default=5)
    unite = serializers.PrimaryKeyRelatedField(
        queryset=UniteOrganisationnelle.objects.all(), required=False
    )
    motif = serializers.ChoiceField(choices=list(Motif.LABELS.items()), required=False)


def agents_en_service(jour: date):
    """The agents not out of service on the day (D7), with everything the forecast reads:
    contracts, suspensions with their reprise, assignments and the exit (D15)."""
    contrats = Contrat.objects.select_related("operation")
    suspensions = Suspension.objects.select_related(
        "type_suspension", "operation", "reprise__operation"
    )
    affectations = Affectation.objects.select_related("unite", "fonction", "operation")
    return (
        Agent.objects.exclude(pk__in=Agent.objects.sortis(jour).values("pk"))
        .select_related("sortie__operation")
        .prefetch_related(
            Prefetch("contrats", queryset=contrats),
            Prefetch("suspensions", queryset=suspensions),
            Prefetch("affectations", queryset=affectations),
        )
        .order_by("nom", "postnom", "prenom", "pk")
    )


def _nom(agent: Agent) -> str:
    return " ".join(p for p in (agent.nom, agent.postnom, agent.prenom) if p)


def ligne(agent: Agent, retraite: Retraite, jour: date) -> dict:
    affectation = agent.affectation_au(jour)
    return {
        "id": agent.pk,
        "matricule": agent.matricule,
        "nom": _nom(agent),
        "unite": affectation.unite.nom if affectation else None,
        "fonction": affectation.fonction.nom if affectation else None,
        "date_naissance": agent.date_naissance,
        "date_engagement": agent.date_engagement,
        "retraite": retraite.as_dict(),
    }


def prevision(jour: date, horizon: int = 5, unite=None, motif: str | None = None) -> dict:
    """The overdue agents first (D8), then one group per year from the current one,
    `horizon` years in all, each sorted by date then name (D10, D11). Raises
    ParametreManquant when a parameter has no value today (D4)."""
    seuils = Seuils.au(jour)
    unites = sous_unites(unite.pk) if unite else None
    derniere = jour.year + horizon - 1
    en_retard, annees = [], {annee: [] for annee in range(jour.year, derniere + 1)}
    for agent in agents_en_service(jour):
        retraite = retraite_prevue(agent, jour, seuils)
        if retraite is None or (motif and retraite.motif != motif):
            continue
        if unites is not None:
            affectation = agent.affectation_au(jour)
            if affectation is None or affectation.unite_id not in unites:
                continue
        if retraite.marque == EN_RETARD:
            en_retard.append((agent, retraite))
        elif retraite.date.year <= derniere:
            annees[retraite.date.year].append((agent, retraite))

    def lignes(rows):
        rows.sort(key=lambda pair: pair[1].date)  # stable: the name order stays
        return [ligne(agent, retraite, jour) for agent, retraite in rows]

    return {
        "date": jour,
        "seuils": seuils._asdict(),
        "horizon": horizon,
        "en_retard": lignes(en_retard),
        "annees": [{"annee": annee, "agents": lignes(rows)} for annee, rows in annees.items()],
    }


ENTETES = ["Année", "Matricule", "Agent", "Unité", "Fonction", "Date de naissance",
           "Date d'engagement", "Retraite prévue le", "Motif", "Échéance",
           "Observations"]  # fmt: skip
LARGEURS = [12, 14, 32, 30, 30, 16, 16, 18, 20, 14, 36]
FORMAT_DATE = "DD/MM/YYYY"


def _observations(retraite: dict) -> str:
    notes = []
    if retraite["carriere_suspendue"]:
        notes.append("Carrière suspendue")
    if retraite["donnees_incompletes"]:
        notes.append("Données incomplètes")
    if retraite["date_sortie"]:
        notes.append(f"Sortie validée au {fr(retraite['date_sortie'])}")
    return " ; ".join(notes)


def classeur(data: dict) -> bytes:
    """The forecast as an .xlsx (D13): a title row with the day and the parameter values,
    the header, then one row per agent in the page's order."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Prévisions de retraite"
    seuils = data["seuils"]
    ws.append([f"Prévisions de retraite au {fr(data['date'])} — âge de la retraite "
               f"{seuils['age']} ans, durée de carrière {seuils['carriere']} ans"])  # fmt: skip
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(ENTETES)
    for cell in ws[3]:
        cell.font = Font(bold=True)
    groupes = [("En retard", data["en_retard"])]
    groupes += [(groupe["annee"], groupe["agents"]) for groupe in data["annees"]]
    for annee, rows in groupes:
        for row in rows:
            r = row["retraite"]
            ws.append([annee, row["matricule"], row["nom"], row["unite"], row["fonction"],
                       row["date_naissance"], row["date_engagement"], r["date"], r["motif_nom"],
                       MARQUES.get(r["marque"], ""), _observations(r)])  # fmt: skip
            for col in (6, 7, 8):
                ws.cell(row=ws.max_row, column=col).number_format = FORMAT_DATE
    for index, largeur in enumerate(LARGEURS, start=1):
        ws.column_dimensions[get_column_letter(index)].width = largeur
    ws.freeze_panes = "A4"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
