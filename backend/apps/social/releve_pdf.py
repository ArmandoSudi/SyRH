"""The statement of disputes for the provider (specs/2026-12-28-dispute-statement D8).

It leaves the ARPTC: beside what the provider itself wrote, it gives no name, neither the
beneficiary's of a voucher nor another provider's.
"""

import io
from decimal import Decimal
from xml.sax.saxutils import escape

from django.core.exceptions import ValidationError
from django.utils import timezone
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer
from reportlab.platypus import Table as Tableau

from apps.core.pdf import ARPTC, BLEU, ENCRE, FILET, FOND, GRAS, GRIS, LOGO_ARPTC, TEXTE, style
from apps.referentiels.models import fr
from apps.validations.models import StatutOperation

from .controle import Anomalie, Controle, LigneControlee, controler, nombre
from .models import FactureSoins

PAS_VALIDEE = "Le relevé s'édite une fois la facture validée."
RIEN_CONTESTE = "Rien n'est contesté sur cette facture : il n'y a pas de relevé."
# Said without the name the screen gives (D8).
SANS_NOM = {
    Anomalie.PATIENT: "Le patient n'est pas le bénéficiaire du bon.",
    Anomalie.PRESTATAIRE: "Le bon n'est pas pour votre établissement.",
    Anomalie.DEJA_FACTURE: "Ce bon et cet acte ont déjà été facturés.",
}
TITRES = ("Patient", "Soins", "Bon", "Acte", "Facturé", "Admis", "Contesté", "Motif")
LARGEURS = [m * mm for m in (38, 23, 26, 52, 21, 21, 21, 67)]


def releve(facture: FactureSoins) -> bytes:
    if facture.operation is None or facture.operation.statut != StatutOperation.VALIDEE:
        raise ValidationError(PAS_VALIDEE)
    fait = controler(facture)
    if fait.conteste <= 0:
        raise ValidationError(RIEN_CONTESTE)
    return produire(fait)


def motif(c: LigneControlee) -> str:
    """Social's own reason when it decided, otherwise the control's."""
    if c.ligne.motif_admis:
        return c.ligne.motif_admis
    return " ".join(SANS_NOM.get(code, texte) for code, texte in c.anomalies)


def produire(fait: Controle) -> bytes:
    facture = fait.facture
    sortie = io.BytesIO()
    document = SimpleDocTemplate(
        sortie, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm,
        topMargin=12 * mm, bottomMargin=14 * mm, title=f"Relevé des contestations {facture.numero}",
        author=ARPTC, creator="SyRH",
    )  # fmt: skip
    document.build(
        [*_en_tete(facture), _lignes(fait), Spacer(0, 5 * mm), KeepTogether(_fin(fait))],
        onFirstPage=_pied(facture), onLaterPages=_pied(facture),
    )  # fmt: skip
    return sortie.getvalue()


def _texte(valeur: str, taille: float = 8, couleur=ENCRE, **autres) -> Paragraph:
    return Paragraph(escape(valeur), style("t", taille, couleur, **autres))


def _montant(valeur: Decimal) -> Paragraph:
    return _texte(nombre(valeur), alignment=2)


def _en_tete(facture: FactureSoins) -> list:
    titre = Paragraph("<b>Relevé des contestations</b>", style("titre", 17, BLEU, alignment=2))
    sous = Paragraph(
        f"<b>Facture {escape(facture.numero)}</b> du {fr(facture.date_facture)}<br/>"
        f"Soins de {facture.mois:%m/%Y}, montants en {facture.devise}<br/>"
        f"Établi le {fr(timezone.localdate())}",
        style("sous", 9, alignment=2),
    )
    logo = Image(str(LOGO_ARPTC), width=41 * mm, height=22 * mm, kind="proportional", hAlign="LEFT")
    return [
        Tableau([[logo, [titre, Spacer(0, 2 * mm), sous]]], colWidths=[60 * mm, 209 * mm],
                style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 0),
                       ("RIGHTPADDING", (-1, 0), (-1, -1), 0)]),
        _texte(ARPTC, 9),
        _texte("Direction des Ressources humaines — Service Social", 9, GRIS),
        Spacer(0, 4 * mm),
        Paragraph(f"À l'attention de : <b>{escape(facture.prestataire.nom)}</b>", style("a", 11)),
        Spacer(0, 2 * mm),
        _texte("Après contrôle de votre facture, l'ARPTC ne prend pas en charge les montants "
               "suivants. Une ligne corrigée peut figurer sur une prochaine facture.", 9),
        Spacer(0, 3 * mm),
    ]  # fmt: skip


def _lignes(fait: Controle) -> Tableau:
    rangs = [[Paragraph(f"<b>{t}</b>", style("h", 8, alignment=2 if 4 <= i <= 6 else 0))
              for i, t in enumerate(TITRES)]]  # fmt: skip
    for c in fait.lignes:
        if c.conteste <= 0:
            continue
        ligne = c.ligne
        rangs.append([
            _texte(ligne.patient), _texte(fr(ligne.date_soins)), _texte(ligne.numero_bon or "—"),
            _texte(" — ".join(filter(None, (ligne.code, ligne.libelle)))), _montant(ligne.montant),
            _montant(c.admis), _montant(c.conteste), _texte(motif(c)),
        ])  # fmt: skip
    if fait.ecart_total > 0:
        rangs.append([
            _texte("Total de la facture au-dessus de la somme des lignes"), "", "", "",
            _montant(fait.ecart_total), _montant(Decimal(0)), _montant(fait.ecart_total),
            _texte("Aucune ligne ne justifie ce montant."),
        ])  # fmt: skip
    styles = [
        ("BACKGROUND", (0, 0), (-1, 0), FOND),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, FILET),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if fait.ecart_total > 0:
        styles.append(("SPAN", (0, -1), (3, -1)))
    return Tableau(rangs, colWidths=LARGEURS, repeatRows=1, style=styles)


def _fin(fait: Controle) -> list:
    devise = fait.facture.devise
    totaux = Tableau(
        [[_texte(libelle, 10), Paragraph(f"<b>{nombre(valeur)} {devise}</b>",
                                         style("v", 10, alignment=2))]
         for libelle, valeur in (("Total de votre facture", fait.facture.total_annonce),
                                 ("Montant contesté", fait.conteste),
                                 ("Montant à payer", fait.a_payer))],
        colWidths=[60 * mm, 45 * mm], hAlign="RIGHT",
        style=[("LINEABOVE", (0, -1), (-1, -1), 1, BLEU)],
    )  # fmt: skip
    cases = Tableau(
        [[[Paragraph(f"<b>{titre}</b>", style("s", 9)), _texte(aide, 8, GRIS)]
          for titre, aide in (("Pour l'ARPTC, Service Social", "Nom, date, signature et cachet"),
                              ("Reçu par le prestataire", "Nom, date, signature et cachet"))]],
        colWidths=[134.5 * mm] * 2, rowHeights=[28 * mm],
        style=[("BOX", (0, 0), (0, 0), 0.8, FILET), ("BOX", (1, 0), (1, 0), 0.8, FILET),
               ("VALIGN", (0, 0), (-1, -1), "TOP")],
    )  # fmt: skip
    return [totaux, Spacer(0, 6 * mm), cases]


def _pied(facture: FactureSoins):
    def dessiner(canvas, document):
        canvas.saveState()
        canvas.setFont(TEXTE, 8)
        canvas.setFillColor(GRIS)
        large, _ = landscape(A4)
        canvas.drawString(14 * mm, 8 * mm, f"Facture {facture.numero} — {facture.prestataire.nom}")
        canvas.setFont(GRAS, 8)
        canvas.drawRightString(large - 14 * mm, 8 * mm, f"Page {document.page}")
        canvas.restoreState()

    return dessiner
