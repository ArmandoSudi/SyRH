"""Drawing a document issued (D1, D11): plain values in, a PDF out."""

import io
import re
from dataclasses import dataclass
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
)

from apps.core.pdf import ARPTC, BLEU, ENCRE, FILET, GRAS, GRIS, LOGO_ARPTC, TEXTE, style

from .champs import en_lettres

ROUGE = "#B42318"
LIEU = "Kinshasa"


@dataclass(frozen=True)
class Page:
    numero: str
    jour: date
    titre: str
    corps: str
    signataire: str
    adresse: str = ""
    annule: bool = False


def _riche(texte: str) -> str:
    """The text for ReportLab: everything is plain but **bold**."""
    return re.sub(r"\*\*(\S(?:.*?\S)?)\*\*", r"<b>\1</b>", escape(texte))


def _corps(texte: str) -> list:
    """A paragraph per block of lines, a list item per line that starts with « - »."""
    normal = style("corps", 11, alignment=4, spaceAfter=3.2 * mm)
    normal.leading = 16.5
    puce = style("puce", 11, leftIndent=7 * mm, bulletIndent=2 * mm, spaceAfter=1.2 * mm)
    puce.leading = 16.5
    suite: list = []
    bloc: list[str] = []

    def fermer() -> None:
        if bloc:
            suite.append(Paragraph("<br/>".join(bloc), normal))
            bloc.clear()

    for ligne in texte.replace("\r\n", "\n").split("\n"):
        ligne = ligne.strip()
        if ligne.startswith("- "):
            fermer()
            suite.append(Paragraph(_riche(ligne[2:]), puce, bulletText="•"))
        elif ligne:
            bloc.append(_riche(ligne))
        else:
            fermer()
    fermer()
    return suite


def _en_tete(page: Page) -> list:
    logo = Image(str(LOGO_ARPTC))
    logo._restrictSize(30 * mm, 22 * mm)
    nom = Paragraph(f"<b>{escape(ARPTC)}</b>", style("arptc", 10, BLEU))
    adresse = Paragraph(escape(page.adresse).replace("\n", "<br/>"), style("adresse", 8, GRIS))
    table = Table([[logo, [nom, Spacer(0, 1 * mm), adresse]]], colWidths=[36 * mm, 134 * mm])
    table.setStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)])
    return [table, Spacer(0, 3 * mm), HRFlowable(width="100%", color=FILET, thickness=0.8)]


def produire(page: Page) -> bytes:
    sortie = io.BytesIO()
    document = SimpleDocTemplate(
        sortie, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=14 * mm,
        bottomMargin=20 * mm, title=f"{page.titre or 'Document'} {page.numero}", author=ARPTC,
        creator="SyRH",
    )  # fmt: skip
    contenu = [
        *_en_tete(page),
        Spacer(0, 5 * mm),
        Paragraph(f"N° {escape(page.numero)}", style("numero", 9, GRIS)),
        Spacer(0, 9 * mm),
    ]
    if page.titre:
        titre = style("titre", 16, ENCRE, alignment=1)
        contenu += [Paragraph(f"<b>{_riche(page.titre)}</b>", titre), Spacer(0, 9 * mm)]
    contenu += _corps(page.corps)
    droite = style("signature", 11, leftIndent=85 * mm, alignment=1)
    contenu.append(KeepTogether([
        Spacer(0, 8 * mm),
        Paragraph(f"Fait à {LIEU}, le {en_lettres(page.jour)}", droite),
        Spacer(0, 6 * mm),
        Paragraph(f"<b>{_riche(page.signataire)}</b>", droite),
        Spacer(0, 28 * mm),
    ]))  # fmt: skip

    def decor(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(TEXTE, 7.5)
        canvas.setFillColor(GRIS)
        canvas.drawString(20 * mm, 11 * mm, page.numero)
        canvas.drawRightString(190 * mm, 11 * mm, f"Page {doc.page}")
        if page.annule:
            canvas.translate(105 * mm, 150 * mm)
            canvas.rotate(38)
            canvas.setFillColor(ROUGE, alpha=0.22)
            canvas.setFont(GRAS, 92)
            canvas.drawCentredString(0, 0, "ANNULÉ")
        canvas.restoreState()

    document.build(contenu, onFirstPage=decor, onLaterPages=decor)
    return sortie.getvalue()
