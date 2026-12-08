"""The month's internship allowances, « Primes du mois » (interns D15, D16). Live: nothing is
stored until pay takes the list over (Milestone 6)."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.agents.jours_paie import fin_du_mois
from apps.referentiels.models import fr

from .models import Stage

CENT = Decimal("0.01")


def montant(prime: Decimal, jours: int, jours_mois: int) -> Decimal:
    """D16: the full amount for a full month, else pro rata of the calendar days."""
    return (prime * jours / jours_mois).quantize(CENT, ROUND_HALF_UP)


def primes(debut: date) -> dict:
    """The validated internships with an allowance and days in the month starting on `debut`.
    The total adds the rounded lines."""
    fin = fin_du_mois(debut)
    stages = (
        Stage.objects.valides()
        .complets()
        .filter(prime__isnull=False, date_debut__lte=fin, fin__gte=debut)
        .select_related("stagiaire", "type", "unite")
        .order_by("stagiaire__nom", "stagiaire__postnom", "stagiaire__prenom", "date_debut", "pk")
    )
    lignes, total = [], Decimal("0.00")
    for stage in stages:
        du, au = max(stage.date_debut, debut), min(stage.fin, fin)
        jours = (au - du).days + 1
        somme = montant(stage.prime, jours, fin.day)
        total += somme
        lignes.append({
            "stage": stage.pk,
            "stagiaire": stage.stagiaire_id,
            "stagiaire_nom": str(stage.stagiaire),
            "type_nom": stage.type.nom,
            "unite_nom": stage.unite.nom,
            "du": du,
            "au": au,
            "jours": jours,
            "prime": str(stage.prime),
            "montant": str(somme),
        })  # fmt: skip
    return {
        "mois": debut.strftime("%Y-%m"),
        "debut": debut,
        "fin": fin,
        "jours": fin.day,
        "lignes": lignes,
        "total": str(total),
    }


def classeur(data: dict) -> bytes:
    """The same figures as an .xlsx."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Primes"
    ws.append([f"Primes de stage du {fr(data['debut'])} au {fr(data['fin'])}, en USD"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Stagiaire", "Type de stage", "Unité d'accueil", "Du", "Au", "Jours",
               "Prime mensuelle", "Montant du mois"])  # fmt: skip
    for li in data["lignes"]:
        ws.append([li["stagiaire_nom"], li["type_nom"], li["unite_nom"], li["du"], li["au"],
                   li["jours"], Decimal(li["prime"]), Decimal(li["montant"])])  # fmt: skip
    ws.append(["Total", *[None] * 6, Decimal(data["total"])])
    for row in ws.iter_rows(min_row=3):
        row[3].number_format = row[4].number_format = "DD/MM/YYYY"
        row[6].number_format = row[7].number_format = "#,##0.00"
    for row in (2, ws.max_row):
        for cell in ws[row]:
            cell.font = Font(bold=True)
    for index, largeur in enumerate([34, 24, 36, 12, 12, 8, 18, 18], start=1):
        ws.column_dimensions[get_column_letter(index)].width = largeur
    ws.freeze_panes = "A3"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
