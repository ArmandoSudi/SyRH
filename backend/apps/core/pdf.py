"""What the PDF files of SyRH share: the font, the colours, the ARPTC's logo and name, and the
answer that serves one (voucher printing D24, specs/2026-12-27-voucher-printing). Importing this
module registers the fonts."""

from pathlib import Path

from django.http import HttpResponse
from django.utils.http import content_disposition_header
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

GABARITS = Path(__file__).parent / "gabarits"
LOGO_ARPTC = GABARITS / "logo-arptc.jpg"
ARPTC = "Autorité de Régulation de la Poste et des Télécommunications du Congo"

TEXTE, GRAS = "PlusJakartaSans", "PlusJakartaSans-Bold"
pdfmetrics.registerFont(TTFont(TEXTE, GABARITS / "PlusJakartaSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont(GRAS, GABARITS / "PlusJakartaSans-Bold.ttf"))
pdfmetrics.registerFontFamily(TEXTE, normal=TEXTE, bold=GRAS, italic=TEXTE, boldItalic=GRAS)

BLEU = HexColor("#0270BC")  # the logo's
ENCRE, GRIS = HexColor("#1B2430"), HexColor("#5B6675")
FILET, FOND = HexColor("#C9D1DA"), HexColor("#EAF2F8")


def style(nom: str, taille: float, couleur=ENCRE, **autres) -> ParagraphStyle:
    # Without splitLongWords, a name without spaces would leave its column.
    return ParagraphStyle(
        nom, fontName=TEXTE, fontSize=taille, leading=taille * 1.25, textColor=couleur,
        splitLongWords=1, **autres,
    )  # fmt: skip


def reponse_pdf(nom: str, contenu: bytes) -> HttpResponse:
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = content_disposition_header(True, nom)
    reponse["X-Content-Type-Options"] = "nosniff"
    reponse["Cache-Control"] = "private, no-store"
    return reponse
