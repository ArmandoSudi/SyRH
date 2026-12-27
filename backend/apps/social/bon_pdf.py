"""Drawing the care voucher (voucher printing D5 to D9, specs/2026-12-27-voucher-printing).

Plain values in, a PDF out: nothing here reads the database. bons.imprimer() gives the values.
One A4 page: the text goes down in size until it holds above the signatures.
"""

import io
from dataclasses import dataclass
from datetime import date
from xml.sax.saxutils import escape

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from apps.core.pdf import (
    ARPTC,
    BLEU,
    ENCRE,
    FILET,
    FOND,
    GRAS,
    GRIS,
    LOGO_ARPTC,
    TEXTE,
    style,
)  # fmt: skip
from apps.referentiels.models import fr

LARGEUR, HAUTEUR = A4
MARGE = 18 * mm
UTILE = LARGEUR - 2 * MARGE
DROITE = LARGEUR - MARGE
ETIQUETTE = 48 * mm
SIGNATURES = 48 * mm
COTE_QR = 34 * mm
TAILLES = (11, 10, 9, 8, 7, 6)  # the last two for names no one has

TITRE, TITRE_URGENCE = "Bon de soins", "Bon d'urgence"
A_VERIFIER = (
    "Pour vérifier ce bon, contactez le Service Social de l'ARPTC et donnez-lui ce code, ou "
    "faites-lui lire le QR code."
)


@dataclass(frozen=True)
class Bon:
    """A voucher and this print of it. `duplicata` is 0 for the first; `date_soins` is given for
    an emergency only (D7)."""

    numero: str
    code: str  # eight characters
    beneficiaire: str
    lien: str
    naissance: date
    agent: str
    matricule: str
    prestataire: str
    type_soin: str
    date_emission: date
    date_fin: date
    emetteur: str
    imprime_le: date
    duplicata: int = 0
    date_soins: date | None = None


def en_groupes(code: str) -> str:
    """« K7QF-2M9X », as it is printed and read aloud."""
    return f"{code[:4]}-{code[4:]}"


def produire(bon: Bon) -> bytes:
    sortie = io.BytesIO()
    c = Canvas(sortie, pagesize=A4)
    titre = TITRE_URGENCE if bon.date_soins else TITRE
    c.setTitle(f"{titre} {bon.numero}")
    c.setAuthor(ARPTC)
    c.setCreator("SyRH")
    y = _en_tete(c, bon, titre)
    bas = MARGE + SIGNATURES + COTE_QR + 8 * mm
    for taille in TAILLES:
        blocs = _blocs(bon, taille)
        if sum(haut for *_, haut in blocs) <= y - bas:
            break
    _contenu(c, blocs, y, taille)
    _verification(c, bon, MARGE + SIGNATURES + 4 * mm)
    _signatures(c)
    c.showPage()
    c.save()
    return sortie.getvalue()


def _en_tete(c: Canvas, bon: Bon, titre: str) -> float:
    haut = HAUTEUR - MARGE
    c.drawImage(
        str(LOGO_ARPTC), MARGE, haut - 24 * mm, width=45 * mm, height=24 * mm,
        preserveAspectRatio=True, anchor="nw", mask="auto",
    )  # fmt: skip
    c.setFillColor(BLEU)
    c.setFont(GRAS, 20)
    c.drawRightString(DROITE, haut - 16, titre)
    c.setFillColor(ENCRE)
    c.setFont(GRAS, 14)
    c.drawRightString(DROITE, haut - 35, f"N° {bon.numero}")
    c.setFont(TEXTE, 8)
    c.setFillColor(GRIS)
    c.drawRightString(DROITE, haut - 48, f"Imprimé le {fr(bon.imprime_le)}")
    if bon.duplicata:
        marque = f"DUPLICATA N° {bon.duplicata}"
        large = c.stringWidth(marque, GRAS, 11) + 14
        c.setStrokeColor(ENCRE)
        c.setLineWidth(1.2)
        c.rect(DROITE - large, haut - 72, large, 17, stroke=1, fill=0)
        c.setFillColor(ENCRE)
        c.setFont(GRAS, 11)
        c.drawCentredString(DROITE - large / 2, haut - 67, marque)
    c.setFont(GRAS, 9)
    c.setFillColor(ENCRE)
    c.drawString(MARGE, haut - 86, ARPTC)
    c.setFont(TEXTE, 9)
    c.setFillColor(GRIS)
    c.drawString(MARGE, haut - 98, "Direction des Ressources humaines — Service Social")
    c.setStrokeColor(BLEU)
    c.setLineWidth(1.2)
    c.line(MARGE, haut - 106, DROITE, haut - 106)
    return haut - 114


def _blocs(bon: Bon, taille: float) -> list[tuple]:
    """The rows for a size of text: a heading, or a label and its value, with their height."""
    if bon.date_soins:
        dates = [("Jour des soins", fr(bon.date_soins)), ("Enregistré le", fr(bon.date_emission))]
    else:
        dates = [
            ("Émis le", fr(bon.date_emission)),
            ("Valable jusqu'au", f"{fr(bon.date_fin)} inclus"),
        ]
    sections = [
        ("Bénéficiaire", [("Nom", bon.beneficiaire), ("Lien avec l'agent", bon.lien),
                          ("Date de naissance", fr(bon.naissance))]),
        ("Agent de l'ARPTC", [("Nom", bon.agent), ("Matricule", bon.matricule)]),
        ("Prise en charge", [("Prestataire", bon.prestataire), ("Type de soin", bon.type_soin),
                             *dates, ("Émis par", bon.emetteur or "—")]),
    ]  # fmt: skip
    blocs = []
    for titre, champs in sections:
        blocs.append((titre, None, taille + 13))
        for etiquette, valeur in champs:
            texte = Paragraph(f"<b>{escape(valeur)}</b>", style("valeur", taille))
            _, haut = texte.wrap(UTILE - ETIQUETTE - 2 * mm, HAUTEUR)
            blocs.append((etiquette, texte, haut + taille * 0.7))
        blocs.append(("", None, 6))
    return blocs


def _contenu(c: Canvas, blocs: list[tuple], y: float, taille: float) -> None:
    for etiquette, texte, haut in blocs:
        if texte is not None:
            c.setFont(TEXTE, taille - 1)
            c.setFillColor(GRIS)
            c.drawString(MARGE + 2 * mm, y - taille - 2, etiquette)
            texte.drawOn(c, MARGE + ETIQUETTE, y - texte.height - 2)
        elif etiquette:
            c.setFillColor(FOND)
            c.rect(MARGE, y - haut + 5, UTILE, haut - 5, stroke=0, fill=1)
            c.setFillColor(BLEU)
            c.setFont(GRAS, taille)
            c.drawString(MARGE + 2 * mm, y - (haut - 5) / 2 - taille * 0.36, etiquette)
        y -= haut


def _verification(c: Canvas, bon: Bon, bas: float) -> None:
    """The QR code holds the eight characters and nothing else (D9)."""
    qr = QrCodeWidget(bon.code, barLevel="Q", barBorder=4)
    x0, y0, x1, y1 = qr.getBounds()
    dessin = Drawing(COTE_QR, COTE_QR, transform=[COTE_QR / (x1 - x0), 0, 0,
                                                  COTE_QR / (y1 - y0), 0, 0])  # fmt: skip
    dessin.add(qr)
    renderPDF.draw(dessin, c, MARGE, bas)
    x = MARGE + COTE_QR + 5 * mm
    c.setFillColor(GRIS)
    c.setFont(TEXTE, 9)
    c.drawString(x, bas + COTE_QR - 22, "Code de vérification")
    c.setFillColor(ENCRE)
    c.setFont(GRAS, 20)
    c.drawString(x, bas + COTE_QR - 45, en_groupes(bon.code))
    aide = Paragraph(A_VERIFIER, style("aide", 9, GRIS))
    _, haut = aide.wrap(DROITE - x, HAUTEUR)
    aide.drawOn(c, x, bas + COTE_QR - 54 - haut)


def _signatures(c: Canvas) -> None:
    """Two boxes with room for a stamp (D8)."""
    demi = (UTILE - 6 * mm) / 2
    for rang, (titre, aide) in enumerate((
        ("Pour le Service Social", "Date, signature et cachet"),
        ("Pour le prestataire", "Date des soins, signature et cachet"),
    )):  # fmt: skip
        x = MARGE + rang * (demi + 6 * mm)
        c.setStrokeColor(FILET)
        c.setLineWidth(0.8)
        c.rect(x, MARGE, demi, SIGNATURES - 4 * mm, stroke=1, fill=0)
        haut = MARGE + SIGNATURES - 4 * mm
        c.setFillColor(ENCRE)
        c.setFont(GRAS, 9)
        c.drawString(x + 3 * mm, haut - 14, titre)
        c.setFillColor(GRIS)
        c.setFont(TEXTE, 8)
        c.drawString(x + 3 * mm, haut - 25, aide)
