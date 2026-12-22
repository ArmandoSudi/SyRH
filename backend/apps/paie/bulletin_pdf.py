"""Drawing the payslip (payslip D4 to D15, specs/2026-12-16-payslip-pdf).

Plain values in, a PDF out: nothing here reads the database, so that the payslips, the specimen of
the header and the emails of roadmap 6.20 share the page. impression.py gives the values.

A payslip holds on one A4 page: the text goes down from 8.5 to 7 points until its lines fit. Only
then does a second page follow, with the header again (D13).
"""

import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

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
FILIGRANE = HexColor("#E3E7EC")

LARGEUR, HAUTEUR = A4
MARGE = 15 * mm
UTILE = LARGEUR - 2 * MARGE
LOGO_LARGE, LOGO_HAUT = 45 * mm, 28 * mm
PIED = 38 * mm  # the signatures, on the last page of a payslip
TAILLES = (8.5, 8, 7.5, 7)
LISIBLE = 7  # points
# The right edges of the quantity, the rate and the amount; the description takes what is left.
FIN_MONTANT = LARGEUR - MARGE - 2 * mm
FIN_TAUX = FIN_MONTANT - 31 * mm
FIN_QUANTITE = FIN_TAUX - 36 * mm
DESCRIPTION = FIN_QUANTITE - 25 * mm - MARGE - 2 * mm

MOIS_FR = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip
MOIS_EN = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip

PROVISOIRE = "PROVISOIRE / PROVISIONAL"
SPECIMEN = "SPÉCIMEN / SPECIMEN"
DOUBLE = "DOUBLE PAIE — NE PAS REMETTRE / PARALLEL RUN — DO NOT ISSUE"  # parallel run D5


def nombre(valeur: Decimal, decimales: int = 2) -> str:
    """« 1 021,80 », as on the screens (D14). Never breaks over two lines."""
    return f"{valeur:,.{decimales}f}".replace(",", "\xa0").replace(".", ",")


def mois_bilingue(mois: date) -> tuple[str, str]:
    return (
        f"{MOIS_FR[mois.month - 1]} {mois.year}",
        f"{MOIS_EN[mois.month - 1]} {mois.year}",
    )


@dataclass(frozen=True)
class EnTete:
    """What heads every page: the address, and the logo's bytes or None for the ARPTC's."""

    adresse: str = ""
    logo: bytes | None = None


@dataclass(frozen=True)
class Ligne:
    libelle: str
    libelle_en: str
    quantite: str
    taux: str
    montant: Decimal


@dataclass(frozen=True)
class Bulletin:
    """One payslip. `marie` is False when SyRH cannot tell (D11); `numero_cnss` is empty while the
    affiliation is pending. The taxable base follows the `base_apres` first deductions (D9)."""

    nom: str
    matricule: str
    numero_cnss: str
    classification: str
    fonction: str
    date_engagement: date | None
    annees: int
    marie: bool
    enfants: int
    gains: list[Ligne]
    retenues: list[Ligne]
    avantages: list[Ligne]
    base_imposable: Decimal
    base_apres: int
    total_brut: Decimal
    total_retenues: Decimal
    total_avantages: Decimal
    net: Decimal
    decompte_final: bool = False  # the month pays a final settlement (final settlement D18)


def produire(
    bulletins: Iterable[Bulletin], mois: date, en_tete: EnTete, imprime_le: date, marque: str = ""
) -> bytes:
    """The PDF of the payslips of a month, in the order given, each with its bookmark."""
    sortie = io.BytesIO()
    _Document(sortie, mois, en_tete, imprime_le, marque).ecrire(bulletins)
    return sortie.getvalue()


def _style(nom: str, taille: float, couleur=ENCRE, **autres) -> ParagraphStyle:
    # Without splitLongWords, a name without spaces would leave its column.
    return ParagraphStyle(
        nom, fontName=TEXTE, fontSize=taille, leading=taille * 1.25, textColor=couleur,
        splitLongWords=1, **autres,
    )  # fmt: skip


def _deux(fr: str, en: str) -> str:
    """French, then English in grey."""
    return f'{escape(fr)} <font color="{GRIS.hexval().replace("0x", "#")}">/ {escape(en)}</font>'


@dataclass
class _Rang:
    """A row of the table, measured for a size of text."""

    genre: str  # titre, ligne, info, total, net
    texte: Paragraph
    haut: float
    quantite: str = ""
    taux: str = ""
    montant: str = ""


@dataclass
class _Document:
    sortie: io.BytesIO
    mois: date
    en_tete: EnTete
    imprime_le: date
    marque: str
    canvas: Canvas = field(init=False)

    def __post_init__(self):
        self.canvas = Canvas(self.sortie, pagesize=A4)
        fr, en = mois_bilingue(self.mois)
        titre = f"Bulletin de paie / Pay slip, {fr} / {en}"
        self.canvas.setTitle(f"{titre} ({self.marque})" if self.marque else titre)
        self.canvas.setAuthor(ARPTC)
        self.canvas.setCreator("SyRH")
        self.canvas.setSubject(titre)
        self._fond()

    def ecrire(self, bulletins: Iterable[Bulletin]) -> None:
        for numero, bulletin in enumerate(bulletins):
            cle = f"bulletin-{numero}"
            self.canvas.bookmarkPage(cle)
            self.canvas.addOutlineEntry(f"{bulletin.nom} ({bulletin.matricule})", cle)
            self._bulletin(bulletin)
        self.canvas.save()

    # The header is the same on every page: drawn once, then referred to, logo included (D5).

    def _fond(self) -> None:
        c = self.canvas
        c.beginForm("fond", 0, 0, LARGEUR, HAUTEUR)
        if self.marque:
            c.saveState()
            c.translate(LARGEUR / 2, HAUTEUR / 2 - 20 * mm)
            c.rotate(52)
            c.setFillColor(FILIGRANE)
            c.setFont(GRAS, 42)
            c.drawCentredString(0, 0, self.marque)
            c.restoreState()
        haut = HAUTEUR - MARGE
        logo = ImageReader(
            io.BytesIO(LOGO_ARPTC.read_bytes() if self.en_tete.logo is None else self.en_tete.logo)
        )
        large, hauteur = logo.getSize()
        echelle = min(LOGO_LARGE / large, LOGO_HAUT / hauteur)
        large, hauteur = large * echelle, hauteur * echelle
        c.drawImage(logo, MARGE, haut - hauteur, large, hauteur, mask="auto")

        droite = LARGEUR - MARGE
        c.setFillColor(BLEU)
        c.setFont(GRAS, 15)
        c.drawRightString(droite, haut - 12, "Bulletin de paie / Pay slip")
        fr, en = mois_bilingue(self.mois)
        c.setFillColor(ENCRE)
        c.setFont(GRAS, 10)
        c.drawRightString(droite, haut - 27, f"{fr[0].upper()}{fr[1:]} / {en}")
        c.setFont(TEXTE, 7.5)
        c.setFillColor(GRIS)
        c.drawRightString(droite, haut - 39, f"Imprimé le / Printed on {self.imprime_le:%d/%m/%Y}")
        bloc = Paragraph(
            f"<b>{_deux('Direction des Ressources humaines', 'Human Resources Department')}</b>"
            + "".join(f"<br/>{escape(li)}" for li in self.en_tete.adresse.splitlines()),
            _style("adresse", 7.5, alignment=TA_RIGHT),
        )
        _, h = bloc.wrap(UTILE - LOGO_LARGE - 8 * mm, HAUTEUR)
        bloc.drawOn(c, MARGE + LOGO_LARGE + 8 * mm, haut - 46 - h)
        # Below whichever is taller, the logo or the text.
        self.sous_en_tete = haut - max(LOGO_HAUT, 46 + h) - 3 * mm
        c.setStrokeColor(BLEU)
        c.setLineWidth(1.2)
        c.line(MARGE, self.sous_en_tete, droite, self.sous_en_tete)
        c.endForm()

    def _identification(self, b: Bulletin) -> float:
        """Who is paid, in two columns, each as tall as it needs. Returns where it ends."""
        gauche = [
            ("Nom", "Name", b.nom),
            ("Matricule", "Staff number", b.matricule),
            ("N° CNSS", "CNSS number", b.numero_cnss or "en cours / pending"),
            ("Classification", "Grade", b.classification),
            ("Fonction", "Position", b.fonction or "—"),
        ]
        ans = f"{b.annees} an{'s' if b.annees > 1 else ''} / {b.annees} year" + (
            "" if b.annees == 1 else "s"
        )
        engagement = f"{b.date_engagement:%d/%m/%Y}" if b.date_engagement else "—"
        droite = [
            ("Date d'engagement", "Hiring date", engagement),
            ("Ancienneté", "Seniority", ans),
            *([("État civil", "Marital status", "Marié / Married")] if b.marie else []),
            ("Enfants à charge", "Dependent children", str(b.enfants)),
        ]
        haut = self.sous_en_tete - 3 * mm
        if b.decompte_final:
            self.canvas.setFillColor(BLEU)
            self.canvas.setFont(GRAS, 10)
            self.canvas.drawString(MARGE, haut - 8, "Décompte final / Final settlement")
            haut -= 15
        colonne = UTILE / 2
        bas = haut
        for rang, champs in enumerate((gauche, droite)):
            y, x = haut, MARGE + rang * (colonne + 2 * mm)
            etiquette = 33 * mm if rang == 0 else 48 * mm
            large = colonne - etiquette - 4 * mm
            for fr, en, valeur in champs:
                nom = Paragraph(_deux(fr, en), _style("champ", 7, GRIS))
                # A very long name or function takes a smaller text rather than the page.
                taille = 8 if len(valeur) < 120 else 7
                texte = Paragraph(f"<b>{escape(valeur)}</b>", _style("valeur", taille))
                _, hn = nom.wrap(etiquette, HAUTEUR)
                _, hv = texte.wrap(large, HAUTEUR)
                nom.drawOn(self.canvas, x, y - hn - 0.6)
                texte.drawOn(self.canvas, x + etiquette, y - hv)
                y -= max(hn + 0.6, hv) + 2
            bas = min(bas, y)
        return bas - 2 * mm

    def _rangs(self, b: Bulletin, taille: float) -> list[_Rang]:
        """The table for a size of text; the rows tighten with it."""
        style = _style("ligne", taille)
        marge = {8.5: 6.5, 8: 5, 7.5: 3.5, 7: 2}[taille]

        def rang(genre, fr, en, montant="", quantite="", taux="") -> _Rang:
            texte = _deux(fr, en)
            if genre in ("titre", "total", "net"):
                texte = f"<b>{texte}</b>"
            p = Paragraph(texte, style)
            large = DESCRIPTION if quantite or taux else FIN_TAUX - MARGE - 4 * mm
            _, h = p.wrap(large, HAUTEUR)
            return _Rang(
                genre, p, h + marge + (3 if genre == "net" else 0), quantite, taux, montant
            )

        def lignes(contenu: list[Ligne]) -> list[_Rang]:
            return [
                rang("ligne", li.libelle, li.libelle_en, nombre(li.montant), li.quantite, li.taux)
                for li in contenu
            ]

        retenues = lignes(b.retenues)
        retenues.insert(
            b.base_apres,
            rang("info", "Base imposable", "Taxable base", taux=nombre(b.base_imposable)),
        )
        return [
            rang("titre", "Gains", "Earnings"),
            *lignes(b.gains),
            rang("total", "Total brut", "Gross total", nombre(b.total_brut)),
            rang("titre", "Retenues", "Deductions"),
            *retenues,
            rang("total", "Total des retenues", "Total deductions", nombre(b.total_retenues)),
            rang("titre", "Avantages légaux", "Legal benefits"),
            *lignes(b.avantages),
            rang("total", "Total des avantages", "Total benefits", nombre(b.total_avantages)),
            rang("net", "Net à payer", "Net pay", f"{nombre(b.net)} USD"),
        ]

    def _bulletin(self, b: Bulletin) -> None:
        self.canvas.doForm("fond")
        haut = self._identification(b)
        entete = 15
        place = haut - entete - MARGE
        for taille in TAILLES:
            rangs = self._rangs(b, taille)
            if sum(r.haut for r in rangs) <= place - PIED:
                break
        y = self._colonnes(haut, entete)
        page, debut = 1, True
        for i, r in enumerate(rangs):
            # A title stays with its first line, and the net pay with the signatures.
            besoin = r.haut + (rangs[i + 1].haut if r.genre == "titre" else 0)
            if r.genre == "net":
                besoin += PIED
            if y - besoin < MARGE and not debut:
                self._suite(page)
                page += 1
                y = self._colonnes(self._identification(b), entete)
                debut = True
            self._rang(r, y, taille)
            y -= r.haut
            debut = False
        self._signatures()
        if page > 1:
            self._numero(page)
        self.canvas.showPage()

    def _suite(self, page: int) -> None:
        self._numero(page)
        self.canvas.showPage()
        self.canvas.doForm("fond")

    def _numero(self, page: int) -> None:
        self.canvas.setFont(TEXTE, LISIBLE)
        self.canvas.setFillColor(GRIS)
        self.canvas.drawRightString(LARGEUR - MARGE, MARGE - 10, f"Page {page}")

    def _colonnes(self, y: float, haut: float) -> float:
        c = self.canvas
        c.setFillColor(BLEU)
        c.rect(MARGE, y - haut, UTILE, haut, stroke=0, fill=1)
        c.setFillColor(white)
        c.setFont(GRAS, LISIBLE)
        base = y - haut + 5
        c.drawString(MARGE + 2 * mm, base, "Description")
        c.drawRightString(FIN_QUANTITE, base, "Quantité / Quantity")
        c.drawRightString(FIN_TAUX, base, "Taux, base / Rate, base")
        c.drawRightString(FIN_MONTANT, base, "Montant / Amount USD")
        return y - haut

    def _rang(self, r: _Rang, y: float, taille: float) -> None:
        c = self.canvas
        bas = y - r.haut
        fort = r.genre in ("total", "net")
        if r.genre == "net":
            c.setFillColor(FOND)
            c.rect(MARGE, bas, UTILE, r.haut, stroke=0, fill=1)
        c.setStrokeColor(BLEU if r.genre in ("titre", "net") else FILET)
        c.setLineWidth(0.8 if r.genre in ("titre", "net") else 0.4)
        c.line(MARGE, bas, LARGEUR - MARGE, bas)
        vide = (r.haut - r.texte.height) / 2
        r.texte.drawOn(c, MARGE + 2 * mm, bas + vide)
        base = y - vide - taille  # on the first line of the description
        c.setFillColor(ENCRE)
        c.setFont(GRAS if fort else TEXTE, taille)
        c.drawRightString(FIN_QUANTITE, base, r.quantite)
        c.drawRightString(FIN_TAUX, base, r.taux)
        c.drawRightString(FIN_MONTANT, base, r.montant)

    def _signatures(self) -> None:
        c = self.canvas
        haut = MARGE + PIED - 8 * mm
        c.setStrokeColor(FILET)
        c.setLineWidth(0.6)
        tiers = UTILE / 3
        for rang, (fr, en) in enumerate((
            ("Signature de l'agent, pour acquit", "Received by (signature)"),
            ("Date", "Date"),
            ("Cachet de l'employeur", "Employer's stamp"),
        )):  # fmt: skip
            x = MARGE + rang * tiers
            c.setFillColor(GRIS)
            c.setFont(TEXTE, LISIBLE)
            c.drawString(x, haut, fr)
            if en != fr:
                c.drawString(x, haut - 9, en)
            c.line(x, MARGE, x + tiers - 8 * mm, MARGE)
