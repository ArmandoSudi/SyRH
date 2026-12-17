"""The PDF and the Excel file of a register or of a return (registers D2, D16). Plain tables in, as
etats.py and declarations.py build them. The rows are drawn one by one: a livre de paie has
thousands, and a ReportLab table would be split again at every page."""

import io
from decimal import Decimal

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from apps.referentiels.models import fr

# bulletin_pdf registers the fonts.
from .bulletin_pdf import ARPTC, BLEU, ENCRE, FILET, FOND, GRAS, LOGO_ARPTC, TEXTE, nombre
from .ecarts import nom_mois
from .etats import LIGNE, MONTANT, NOMBRE, SOUS_TOTAL, TAUX, TITRE, TOTAL, Etat, Rang, Tableau
from .etats import TEXTE as EN_TEXTE

LARGEUR, HAUTEUR = landscape(A4)
MARGE = 12 * mm
UTILE = LARGEUR - 2 * MARGE
BAS = 14 * mm
TAILLE, PAS, AIR = 7, 9, 2  # points: the text, its lines, above and below
ALERTE = HexColor("#B42318")


def titre(etat: Etat) -> str:
    suite = "" if etat.officiel else " — PROVISOIRE"
    return f"{etat.libelle} — {nom_mois(f'{etat.mois:%Y-%m}')}{suite}"


def nom(etat: Etat, extension: str) -> str:
    suite = "" if etat.officiel else "-provisoire"
    return f"{etat.fichier}-{etat.mois:%Y-%m}{suite}.{extension}"


def en_texte(valeur, genre: str) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, str):
        return valeur
    if genre == MONTANT:
        return nombre(valeur).replace("-", "−")
    if genre == TAUX:
        return f"{nombre(valeur).rstrip('0').rstrip(',')}\xa0%"
    return str(valeur)


# The PDF.


class _Dessin:
    def __init__(self, etat: Etat):
        self.etat, self.titre = etat, titre(etat)
        self.sortie = io.BytesIO()
        self.canvas = Canvas(self.sortie, pagesize=(LARGEUR, HAUTEUR), lang="fr")
        self.canvas.setTitle(self.titre)
        self.canvas.setAuthor("SyRH")
        self.y = 0.0

    def produire(self) -> bytes:
        self._page()
        for avis in self.etat.avis:
            self._texte(avis, ALERTE)
        for tableau in self.etat.tableaux:
            self._tableau(tableau)
        self.canvas.showPage()
        self.canvas.save()
        return self.sortie.getvalue()

    def _page(self) -> None:
        c = self.canvas
        haut = HAUTEUR - 21 * mm
        c.drawImage(
            str(LOGO_ARPTC), MARGE, haut, width=40 * mm, height=13 * mm,
            preserveAspectRatio=True, anchor="w",
        )  # fmt: skip
        c.setFillColor(ENCRE)
        c.setFont(GRAS, 12)
        c.drawString(58 * mm, haut + 7 * mm, self.titre)
        c.setFont(TEXTE, 7.5)
        c.drawString(58 * mm, haut + 2.5 * mm, ARPTC)
        c.drawString(MARGE, 8 * mm, f"Édité le {fr(timezone.localdate())} — confidentiel")
        c.drawRightString(LARGEUR - MARGE, 8 * mm, f"Page {c.getPageNumber()}")
        self.y = HAUTEUR - 26 * mm

    def _suivante(self) -> None:
        self.canvas.showPage()
        self._page()

    def _texte(self, texte: str, couleur) -> None:
        self.canvas.setFillColor(couleur)
        self.canvas.setFont(TEXTE, 7.5)
        for ligne in simpleSplit(texte, TEXTE, 7.5, UTILE):
            self.y -= 10
            self.canvas.drawString(MARGE, self.y, ligne)
        self.y -= 3

    def _tableau(self, t: Tableau) -> None:
        parts = sum(c.largeur for c in t.colonnes)
        self.largeurs = [UTILE * c.largeur / parts for c in t.colonnes]
        self.genres = [c.genre for c in t.colonnes]
        tetes = Rang("tete", [c.libelle for c in t.colonnes])
        mesures = [(r, *self._mesurer(r)) for r in t.rangs]
        if self.y - BAS < 60:
            self._suivante()
        c = self.canvas
        self.y -= 16
        c.setFillColor(BLEU)
        c.setFont(GRAS, 9.5)
        c.drawString(MARGE, self.y, t.titre)
        self.y -= 5
        self._rang(tetes, *self._mesurer(tetes))
        if not t.rangs:
            self._texte("Aucune ligne.", ENCRE)
        groupe = None
        for i, (rang, textes, haut) in enumerate(mesures):
            # A title stays with its first line.
            besoin = haut + (mesures[i + 1][2] if rang.genre == TITRE else 0)
            if self.y - besoin < BAS:
                self._suivante()
                self._rang(tetes, *self._mesurer(tetes))
                if groupe and rang.genre in (LIGNE, SOUS_TOTAL):
                    suite = Rang(TITRE, [f"{groupe} (suite)"])
                    self._rang(suite, *self._mesurer(suite))
            self._rang(rang, textes, haut)
            if rang.genre in (TITRE, TOTAL):
                groupe = rang.valeurs[0] if rang.genre == TITRE else None

    def _mesurer(self, rang: Rang) -> tuple[list[list[str]], float]:
        """The lines of each cell, and the height of the row."""
        police = TEXTE if rang.genre == LIGNE else GRAS
        if rang.genre == TITRE:
            textes = [simpleSplit(rang.valeurs[0], police, TAILLE, UTILE - 6)]
        else:
            textes = [
                simpleSplit(
                    v if rang.genre == "tete" else en_texte(v, genre), police, TAILLE, large - 6
                )
                for v, genre, large in zip(rang.valeurs, self.genres, self.largeurs, strict=True)
            ]
        return textes, max(1, *map(len, textes)) * PAS + 2 * AIR

    def _rang(self, rang: Rang, textes: list[list[str]], haut: float) -> None:
        c = self.canvas
        if rang.genre in ("tete", TOTAL):
            c.setFillColor(FOND)
            c.rect(MARGE, self.y - haut, UTILE, haut, stroke=0, fill=1)
        c.setStrokeColor(FILET)
        c.setLineWidth(0.4)
        c.line(MARGE, self.y - haut, LARGEUR - MARGE, self.y - haut)
        c.setFillColor(BLEU if rang.genre == TITRE else ENCRE)
        c.setFont(TEXTE if rang.genre == LIGNE else GRAS, TAILLE)
        x = MARGE
        for i, lignes in enumerate(textes):
            large = UTILE if rang.genre == TITRE else self.largeurs[i]
            droite = rang.genre != TITRE and self.genres[i] != EN_TEXTE
            y = self.y - AIR - TAILLE
            for ligne in lignes:
                if droite:
                    c.drawRightString(x + large - 3, y, ligne)
                else:
                    c.drawString(x + 3, y, ligne)
                y -= PAS
            x += large
        self.y -= haut


def pdf(etat: Etat) -> bytes:
    return _Dessin(etat).produire()


# The Excel file: a row per line, whose it is in the first columns; the final totals, no subtotal.

FORMATS = {MONTANT: "#,##0.00", TAUX: '0.00" %"', NOMBRE: "0"}


def excel(etat: Etat) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for t in etat.tableaux:
        _feuille(wb.create_sheet(t.feuille), etat, t)
    sortie = io.BytesIO()
    wb.save(sortie)
    return sortie.getvalue()


def _feuille(ws, etat: Etat, t: Tableau) -> None:
    ws.append([titre(etat)])
    for avis in etat.avis:
        ws.append([avis])
    ws.append([*t.groupes, *(c.libelle for c in t.colonnes)])
    tete = ws.max_row
    genres = [*(EN_TEXTE for _ in t.groupes), *(c.genre for c in t.colonnes)]
    vide = [None] * len(t.groupes)
    for rang in t.rangs:
        if rang.genre == LIGNE:
            ws.append([*rang.groupe, *rang.valeurs])
        elif rang.genre == TOTAL:
            ws.append([*vide, *rang.valeurs])
    fin = ws.max_row - sum(r.genre == TOTAL for r in t.rangs)
    for row in ws.iter_rows():
        for cell, genre in zip(row, genres, strict=False):
            if isinstance(cell.value, str):
                cell.data_type = "s"  # a reason may start with "=": never a formula
            elif isinstance(cell.value, Decimal | int):
                cell.number_format = FORMATS.get(genre, "General")
            if cell.row == tete or cell.row > fin:
                cell.font = Font(bold=True)
            if cell.row == tete:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws["A1"].font = Font(bold=True, size=13)
    largeurs = [*(26 for _ in t.groupes), *(max(12, c.largeur * 4) for c in t.colonnes)]
    for index, largeur in enumerate(largeurs, start=1):
        ws.column_dimensions[get_column_letter(index)].width = largeur
    ws.freeze_panes = f"A{tete + 1}"
    if fin > tete:
        ws.auto_filter.ref = f"A{tete}:{get_column_letter(len(genres))}{fin}"
