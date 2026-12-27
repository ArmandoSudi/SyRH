"""The comparison of a month of the parallel run as a PDF and as an Excel file, with the
explanations and the rows of the filters (parallel run D13, specs/2026-12-22-parallel-run).
Laid out as the control report. Plain values in, as double_comparaison.comparer() gives them."""

import io
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, Table

from apps.core.pdf import BLEU
from apps.referentiels.models import fr

from . import controle_fichiers
from .bulletin_pdf import nombre
from .controle_fichiers import ALERTE, balise, signe
from .ecarts import nom_mois

ETATS = {"a_expliquer": "écarts à expliquer", "expliques": "écarts expliqués"}
A_EXPLIQUER = "À expliquer"


def explication(ecart: dict) -> str:
    ecrite = ecart["explication"]
    if not ecrite or not ecrite["valable"]:
        return A_EXPLIQUER
    jour = date.fromisoformat(ecrite["le"][:10])
    auteur = ecrite["auteur"] or "—"
    return f"{ecrite['cause_libelle']} : {ecrite['motif']} ({auteur}, le {fr(jour)})"


def _montant(valeur: str | None) -> Decimal | None:
    return None if valeur is None else Decimal(valeur)


class Fichier(controle_fichiers.Fichier):
    def __init__(self, rapport: dict, provisoire: bool, filtres: list[str]):
        self.rapport, self.filtres = rapport, filtres
        self.titre = f"Double paie de {nom_mois(rapport['mois'])} — SyRH et la paie officielle"
        if provisoire:
            self.titre += " — PROVISOIRE"

    def _synthese(self) -> Table:
        p, fin, gras, gras_fin = self._p, self._fin, self._gras, self._gras_fin
        totaux = [
            [p("Totaux", gras), p("Paie officielle", gras_fin), p("SyRH", gras_fin),
             p("Écart", gras_fin)]
        ]  # fmt: skip
        for libelle, officiel, syrh in self.totaux():
            entier = isinstance(syrh, int)
            ecart = f"{officiel - syrh:+d}" if entier else signe(officiel - syrh)
            valeurs = [str(v) if entier else nombre(v) for v in (officiel, syrh)]
            totaux.append([p(libelle), *(p(v, fin) for v in (*valeurs, ecart))])
        for libelle, valeur in self.comptes():
            totaux.append([p(libelle), p("", fin), p("", fin), p(valeur, fin)])
        postes = [
            [p("Par rubrique", gras), p("Agents", gras_fin), p("À expliquer", gras_fin),
             p("Effet sur le net", gras_fin)]
        ]  # fmt: skip
        postes += [
            [p(r["libelle"]), p(r["agents"], fin), p(r["a_expliquer"], fin),
             p(signe(Decimal(r["effet"])), fin)]
            for r in self.rapport["postes"]
        ]  # fmt: skip
        gauche = Table(totaux, [45 * mm, 30 * mm, 30 * mm, 27 * mm], style=self._style())
        droite = Table(postes, [58 * mm, 18 * mm, 23 * mm, 30 * mm], style=self._style())
        return Table(
            [[gauche, droite]], [142 * mm, 131 * mm],
            style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)],
        )  # fmt: skip

    def _agents(self, coupe: int):
        p, fin, gras, gras_fin = self._p, self._fin, self._gras, self._gras_fin
        if not self.rapport["agents"]:
            return p("Aucun écart.")
        rangs = [
            [p("Agent", gras), p("Unité", gras), p("Net officiel", gras_fin),
             p("Net SyRH", gras_fin), p("Écart", gras_fin),
             p("Rubriques : officiel, SyRH, écart", gras), p("Explications", gras)]
        ]  # fmt: skip
        for li in self.rapport["agents"]:
            postes, raisons = [], []
            for e in li["ecarts"]:
                montants = ", ".join(self._ou_absent(e[c]) for c in ("officiel", "syrh"))
                texte = f"{e['libelle']} : {montants}, "
                postes.append(f"{balise(texte)}<b>{balise(signe(Decimal(e['ecart'])))}</b>")
                raison = explication(e)
                couleur = ALERTE if raison == A_EXPLIQUER else BLEU
                raisons.append(
                    f"{balise(e['libelle'])} — "
                    f'<font color="#{couleur.hexval()[2:]}">{balise(raison)}</font>'
                )
            rangs.append([
                p(f"{li['matricule']} {li['agent_nom']}"), p(li["unite_nom"]),
                p(self._ou_absent(li["net_officiel"]), fin),
                p(self._ou_absent(li["net_syrh"]), fin),
                p(signe(Decimal(li["ecart"])), gras_fin),
                Paragraph("<br/>".join(postes), self._texte),
                Paragraph("<br/>".join(raisons), self._texte),
            ])  # fmt: skip
        largeurs = [40 * mm, 36 * mm, 20 * mm, 20 * mm, 18 * mm, 67 * mm, 72 * mm]
        return Table(rangs, largeurs, repeatRows=1, splitInRow=coupe, style=self._style())

    @staticmethod
    def _ou_absent(valeur: str | None) -> str:
        return "absent" if valeur is None else nombre(Decimal(valeur))

    def totaux(self) -> list[tuple]:
        officiel, syrh = (self.rapport["totaux"][cle] for cle in ("officiel", "syrh"))
        return [
            ("Agents payés", officiel["agents"], syrh["agents"]),
            ("Net à payer", Decimal(officiel["net"]), Decimal(syrh["net"])),
        ]

    def comptes(self) -> list[tuple[str, int]]:
        return [
            ("Agents comparés", self.rapport["compares"]),
            ("Agents avec un écart", self.rapport["differents"]),
            ("Écarts", self.rapport["ecarts"]),
            ("Écarts à expliquer", self.rapport["a_expliquer"]),
        ]

    def classeur(self) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = "Totaux"
        rangs = [["Total", "Paie officielle", "SyRH", "Écart"]]
        rangs += [[libelle, o, s, o - s] for libelle, o, s in self.totaux()]
        rangs += [[], *([libelle, valeur] for libelle, valeur in self.comptes())]
        rangs += [[], ["Rubrique", "Agents", "À expliquer", "Écart", "Effet sur le net"]]
        rangs += [
            [r["libelle"], r["agents"], r["a_expliquer"], Decimal(r["ecart"]), Decimal(r["effet"])]
            for r in self.rapport["postes"]
        ]
        rangs += [[], ["Cause", "Écarts", "Effet sur le net"]]
        rangs += [[c["libelle"], c["ecarts"], Decimal(c["effet"])] for c in self.rapport["causes"]]
        rangs += [[], *([texte] for texte in self.filtres)]
        for i in self.rapport["incomplets"]:
            rangs.append([f"À compléter : {i['matricule']} {i['agent_nom']}"])
        self._feuille(ws, rangs, [38, 18, 18, 18, 18], figee=False)

        rangs = [["Matricule", "Agent", "Unité", "Net officiel", "Net SyRH", "Écart",
                  "Écarts à expliquer"]]  # fmt: skip
        rangs += [
            [li["matricule"], li["agent_nom"], li["unite_nom"], _montant(li["net_officiel"]),
             _montant(li["net_syrh"]), Decimal(li["ecart"]),
             sum(explication(e) == A_EXPLIQUER for e in li["ecarts"])]
            for li in self.rapport["agents"]
        ]  # fmt: skip
        self._feuille(wb.create_sheet("Agents"), rangs, [14, 34, 34, 14, 14, 14, 18])

        rangs = [["Matricule", "Agent", "Unité", "Rubrique", "Paie officielle", "SyRH", "Écart",
                  "Effet sur le net", "Explication"]]  # fmt: skip
        rangs += [
            [li["matricule"], li["agent_nom"], li["unite_nom"], e["libelle"],
             _montant(e["officiel"]), _montant(e["syrh"]), Decimal(e["ecart"]),
             Decimal(e["effet"]), explication(e)]
            for li in self.rapport["agents"]
            for e in li["ecarts"]
        ]  # fmt: skip
        self._feuille(wb.create_sheet("Écarts"), rangs, [14, 34, 34, 34, 15, 14, 14, 16, 70])
        sortie = io.BytesIO()
        wb.save(sortie)
        return sortie.getvalue()
