"""The control report as a PDF and as an Excel file, with the rows of the filters (control report
D18, specs/2026-12-16-control-report). Plain values in, as controle.lire() gives them."""

import io
from datetime import date
from decimal import Decimal
from xml.sax.saxutils import escape

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.doctemplate import LayoutError

from apps.referentiels.models import fr

# bulletin_pdf registers the fonts.
from .bulletin_pdf import ARPTC, BLEU, ENCRE, GRAS, LOGO_ARPTC, TEXTE, nombre
from .ecarts import nom_mois

GENRES = {"variation": "Variation", "entree": "Entrée", "sortie": "Sortie"}
TOTAUX = (
    ("agents", "Agents payés"), ("total_brut", "Total brut"), ("avantages", "Avantages légaux"),
    ("total_retenues", "Total des retenues"), ("net", "Net à payer"),
)  # fmt: skip
RAPPROCHEMENT = (("entree", "Entrées"), ("sortie", "Sorties"), ("variation", "Variations"))
TRAIT = HexColor("#C9D2DC")
FOND = HexColor("#EEF3F8")
ALERTE = HexColor("#B42318")
A_JUSTIFIER = "À justifier"


def signe(valeur: Decimal) -> str:
    """« +158,20 », « −87,90 »."""
    return ("+" if valeur > 0 else "−" if valeur < 0 else "") + nombre(abs(valeur))


def balise(texte: str) -> str:
    """Text for a Paragraph. The font of SyRH has no arrow: a font every PDF reader has draws it.
    A line breaks neither inside « » nor before a colon."""
    for signe_, colle in (("« ", "«\xa0"), (" »", "\xa0»"), (" :", "\xa0:"), (" ;", "\xa0;")):
        texte = texte.replace(signe_, colle)
    return escape(texte).replace("→", '<font face="Symbol">→</font>')


def justification(cause: dict) -> str:
    """What the files say of an anomaly, or ""."""
    if not cause["anomalie"]:
        return ""
    ecrite = cause["justification"]
    if not ecrite or not ecrite["valable"]:
        return A_JUSTIFIER
    jour = date.fromisoformat(ecrite["le"][:10])
    return f"Justifié par {ecrite['auteur'] or '—'} le {fr(jour)} : {ecrite['motif']}"


class Fichier:
    def __init__(self, rapport: dict, provisoire: bool, filtres: list[str]):
        self.rapport, self.filtres = rapport, filtres
        self.avant, self.apres = nom_mois(rapport["reference"]), nom_mois(rapport["mois"])
        self.titre = f"État de contrôle de la paie — {self.apres} comparé à {self.avant}"
        if provisoire:
            self.titre += " — PROVISOIRE"

    # The PDF.

    def pdf(self) -> bytes:
        try:
            return self._pdf(coupe=0)
        except LayoutError:  # an agent taller than a page
            return self._pdf(coupe=1)

    def _pdf(self, coupe: int) -> bytes:
        base = ParagraphStyle("base", fontName=TEXTE, fontSize=7.5, leading=9.5, textColor=ENCRE)
        self._texte = base
        self._fin = ParagraphStyle("fin", base, alignment=TA_RIGHT)
        self._gras = ParagraphStyle("gras", base, fontName=GRAS)
        self._gras_fin = ParagraphStyle("gras_fin", self._gras, alignment=TA_RIGHT)
        self._titre2 = ParagraphStyle(
            "titre2", self._gras, fontSize=9.5, leading=12, spaceBefore=8, spaceAfter=4,
            textColor=BLEU,
        )  # fmt: skip
        sortie = io.BytesIO()
        document = SimpleDocTemplate(
            sortie, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
            topMargin=26 * mm, bottomMargin=14 * mm, title=self.titre, author="SyRH", lang="fr",
        )  # fmt: skip
        corps = [self._synthese(), *self._incomplets()]
        if self.filtres:
            texte = "Filtres — " + ", ".join(self.filtres) + ". Les totaux ne les suivent pas."
            corps += [Spacer(1, 6), self._p(texte)]
        corps += [self._p("Écarts par agent, en USD", self._titre2), self._agents(coupe)]
        document.build(corps, onFirstPage=self._page, onLaterPages=self._page)
        return sortie.getvalue()

    def _p(self, texte: str, style: ParagraphStyle | None = None) -> Paragraph:
        return Paragraph(balise(str(texte)), style or self._texte)

    def _page(self, canvas, document) -> None:
        largeur, hauteur = document.pagesize
        canvas.saveState()
        haut = hauteur - 21 * mm
        canvas.drawImage(
            str(LOGO_ARPTC), 12 * mm, haut, width=40 * mm, height=13 * mm,
            preserveAspectRatio=True, anchor="w",
        )  # fmt: skip
        canvas.setFillColor(ENCRE)
        canvas.setFont(GRAS, 12)
        canvas.drawString(58 * mm, haut + 7 * mm, self.titre)
        canvas.setFont(TEXTE, 7.5)
        canvas.drawString(58 * mm, haut + 2.5 * mm, ARPTC)
        canvas.drawString(12 * mm, 8 * mm, f"Édité le {fr(timezone.localdate())} — confidentiel")
        canvas.drawRightString(largeur - 12 * mm, 8 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    def _style(self, *autres) -> TableStyle:
        return TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (-1, 0), FOND),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, TRAIT),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            *autres,
        ])  # fmt: skip

    def _synthese(self) -> Table:
        """The totals of both months, beside what leads from one net pay to the other."""
        p, fin, gras, gras_fin = self._p, self._fin, self._gras, self._gras_fin
        totaux = [
            [p("Totaux", gras), p(self.avant, gras_fin), p(self.apres, gras_fin),
             p("Écart", gras_fin)]
        ]  # fmt: skip
        for libelle, avant, apres in self.totaux():
            entier = isinstance(avant, int)
            ecart = f"{apres - avant:+d}" if entier else signe(apres - avant)
            valeurs = [str(v) if entier else nombre(v) for v in (avant, apres)]
            totaux.append([p(libelle), *(p(v, fin) for v in (*valeurs, ecart))])
        rapprochement = [[p("Du net au net", gras), p("Agents", gras_fin), p("Effet", gras_fin)]]
        rapprochement += [
            [p(libelle), p(agents, fin), p(signe(effet), fin)]
            for libelle, agents, effet in self.rapprochement()
        ]
        rapprochement.append([p("Sans écart"), p(self.rapport["inchanges"], fin), p("", fin)])
        gauche = Table(totaux, [45 * mm, 30 * mm, 30 * mm, 27 * mm], style=self._style())
        droite = Table(rapprochement, [45 * mm, 22 * mm, 30 * mm], style=self._style())
        return Table(
            [[gauche, droite]], [142 * mm, 131 * mm],
            style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)],
        )  # fmt: skip

    def _incomplets(self) -> list:
        if not self.rapport["incomplets"]:
            return []
        noms = ", ".join(f"{i['matricule']} {i['agent_nom']}" for i in self.rapport["incomplets"])
        return [Spacer(1, 6), self._p(f"À compléter, non comparés : {noms}.")]

    def _agents(self, coupe: int):
        p, fin, gras, gras_fin = self._p, self._fin, self._gras, self._gras_fin
        if not self.rapport["agents"]:
            return p("Aucun écart.")
        rangs = [
            [p("Agent", gras), p("Unité", gras), p("Net avant", gras_fin), p("Net après", gras_fin),
             p("Écart", gras_fin), p("Rubriques : effet sur le net", gras), p("Causes", gras)]
        ]  # fmt: skip
        for li in self.rapport["agents"]:
            rubriques = (
                "<br/>".join(
                    balise(f"{r['libelle']} : {signe(Decimal(r['effet']))}")
                    for r in li["rubriques"]
                )
                or GENRES[li["genre"]]
            )
            causes = []
            for cause in li["causes"]:
                texte = f"<b>{balise(cause['libelle'])}</b> — {balise(cause['detail'])}"
                if suite := justification(cause):
                    couleur = ALERTE if suite == A_JUSTIFIER else BLEU
                    texte += f'<br/><font color="#{couleur.hexval()[2:]}">{balise(suite)}</font>'
                causes.append(texte)
            rangs.append([
                p(f"{li['matricule']} {li['agent_nom']}"), p(li["unite_nom"]),
                p(nombre(Decimal(li["net_avant"])), fin), p(nombre(Decimal(li["net_apres"])), fin),
                p(signe(Decimal(li["ecart"])), gras_fin),
                Paragraph(rubriques, self._texte), Paragraph("<br/>".join(causes), self._texte),
            ])  # fmt: skip
        largeurs = [42 * mm, 40 * mm, 19 * mm, 19 * mm, 19 * mm, 54 * mm, 80 * mm]
        return Table(rangs, largeurs, repeatRows=1, splitInRow=coupe, style=self._style())

    # What both files read.

    def totaux(self) -> list[tuple]:
        avant, apres = (self.rapport["totaux"][cle] for cle in ("avant", "apres"))
        return [
            (libelle, *(t[champ] if champ == "agents" else Decimal(t[champ])
                        for t in (avant, apres)))
            for champ, libelle in TOTAUX
        ]  # fmt: skip

    def rapprochement(self) -> list[tuple[str, int, Decimal]]:
        lignes = self.rapport["rapprochement"]
        return [
            (libelle, lignes[cle]["agents"], Decimal(lignes[cle]["ecart"]))
            for cle, libelle in RAPPROCHEMENT
        ]

    # The Excel file: the totals, a row per agent, a row per item.

    def classeur(self) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = "Totaux"
        rangs = [["Total", self.avant, self.apres, "Écart"]]
        rangs += [[libelle, a, b, b - a] for libelle, a, b in self.totaux()]
        rangs += [[], ["Du net au net", "Agents", "Effet"], *map(list, self.rapprochement())]
        rangs += [["Sans écart", self.rapport["inchanges"]]]
        rangs += [[], *([texte] for texte in self.filtres)]
        for i in self.rapport["incomplets"]:
            rangs.append([f"À compléter : {i['matricule']} {i['agent_nom']}"])
        self._feuille(ws, rangs, [34, 18, 18, 18], figee=False)

        rangs = [["Matricule", "Agent", "Unité", "Écart de type", "Net avant", "Net après",
                  "Écart", "Causes", "Détail", "Justification"]]  # fmt: skip
        for li in self.rapport["agents"]:
            suites = filter(None, map(justification, li["causes"]))
            rangs.append([
                li["matricule"], li["agent_nom"], li["unite_nom"], GENRES[li["genre"]],
                *(Decimal(li[c]) for c in ("net_avant", "net_apres", "ecart")),
                ", ".join(c["libelle"] for c in li["causes"]),
                "\n".join(c["detail"] for c in li["causes"]), "\n".join(suites),
            ])  # fmt: skip
        self._feuille(wb.create_sheet("Agents"), rangs, [14, 34, 34, 13, 14, 14, 14, 30, 60, 50])

        rangs = [["Matricule", "Agent", "Unité", "Rubrique", "Avant", "Après", "Effet sur le net",
                  "Causes"]]  # fmt: skip
        for li in self.rapport["agents"]:
            libelles = {c["code"]: c["libelle"] for c in li["causes"]}
            rangs += [
                [li["matricule"], li["agent_nom"], li["unite_nom"], r["libelle"],
                 *(Decimal(r[c]) for c in ("avant", "apres", "effet")),
                 ", ".join(libelles[c] for c in r["causes"])]
                for r in li["rubriques"]
            ]  # fmt: skip
        self._feuille(wb.create_sheet("Rubriques"), rangs, [14, 34, 34, 34, 14, 14, 16, 40])
        sortie = io.BytesIO()
        wb.save(sortie)
        return sortie.getvalue()

    def _feuille(self, ws, rangs: list[list], largeurs: list[int], figee: bool = True) -> None:
        for rang in [[self.titre], *rangs]:
            ws.append(rang)
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # a reason may start with "=": never a formula
                    cell.alignment = Alignment(wrap_text=cell.row > 2, vertical="top")
                elif isinstance(cell.value, Decimal):
                    cell.number_format = "#,##0.00"
                    cell.alignment = Alignment(vertical="top")
        ws["A1"].font = Font(bold=True, size=13)
        for cell in ws[2]:
            cell.font = Font(bold=True)
        for index, largeur in enumerate(largeurs, start=1):
            ws.column_dimensions[get_column_letter(index)].width = largeur
        if figee:
            ws.freeze_panes = "A3"
            ws.auto_filter.ref = f"A2:{get_column_letter(len(largeurs))}{ws.max_row}"
