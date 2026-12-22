"""The payslips of a month, from what its closing saved (payslip D1 to D3, D6 to D12, D17, D22,
specs/2026-12-16-payslip-pdf): never the detail of « Calcul », the calculation nor the agent's file.
bulletin_pdf.py draws them."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.validations.models import StatutOperation

from . import bulletin_pdf as pdf
from .bulletin_pdf import nombre
from .double_paie import en_double
from .en_tetes import version_du_mois
from .models import (
    BulletinPaie,
    CloturePaie,
    EnTeteBulletin,
    LigneBulletin,
    NatureRubrique,
    PeriodePaie,
    RoleRubrique,
)

PAS_ENCORE = "Ce mois n'a pas encore de bulletins : ils existent dès que sa clôture est soumise."
REJETEE = (
    "La clôture de ce mois a été rejetée : ses bulletins reviendront avec la prochaine soumission."
)
SANS_CHIFFRES = (
    "Ce mois a été clôturé avant l'enregistrement des chiffres : il n'a pas de bulletins."
)

# The bands of overtime, saved with their French name.
TRANCHES_EN = {
    "Jour ouvrable": "Working day",
    "Nuit": "Night",
    "Repos hebdomadaire": "Weekly rest day",
    "Jour férié": "Public holiday",
}


@dataclass(frozen=True)
class Fichier:
    nom: str
    contenu: bytes


def cloture_imprimable(periode: PeriodePaie) -> CloturePaie:
    """The closing whose payslips are the month's, or why there are none (D1)."""
    cloture = periode.cloture
    if cloture is None:
        raise ValidationError({"mois": [PAS_ENCORE]})
    if cloture.operation.statut == StatutOperation.REJETEE:
        raise ValidationError({"mois": [REJETEE]})
    if not cloture.fait_foi:
        raise ValidationError({"mois": [SANS_CHIFFRES]})
    return cloture


def imprimer(periode: PeriodePaie, agent: int | None = None) -> Fichier | None:
    """The payslip of an agent, None when the month does not pay them; or everyone's, by unit then
    by name."""
    cloture = cloture_imprimable(periode)
    bulletins = cloture.bulletins.defer("detail").order_by("unite_nom", "nom", "matricule")
    if agent is not None:
        bulletins = bulletins.filter(agent_id=agent)
    bulletins = list(bulletins.prefetch_related("lignes__rubrique"))
    if agent is not None and not bulletins:
        return None
    officiel = cloture.operation.statut == StatutOperation.VALIDEE
    double = en_double(periode.mois)  # paid by the official payroll (parallel run D5)
    contenu = pdf.produire(
        (contenu_du_bulletin(b, cloture.jours_mois) for b in bulletins),
        periode.mois,
        en_tete_de(version_du_mois(periode.mois, EnTeteBulletin.objects.all())),
        timezone.localdate(),
        pdf.DOUBLE if double else "" if officiel else pdf.PROVISOIRE,
    )
    seul = bulletins[0] if agent is not None else None
    return Fichier(nom_fichier(periode.mois, seul, officiel, double), contenu)


def un_par_un(periode: PeriodePaie, bulletins: Iterable[BulletinPaie]) -> Iterator[Fichier]:
    """The payslip of each of these, one PDF each, as `imprimer(periode, agent)` gives it; the
    header read once (payslips by email D7, D12, D17). `bulletins` come with their lines."""
    cloture = cloture_imprimable(periode)
    officiel = cloture.operation.statut == StatutOperation.VALIDEE
    en_tete = en_tete_de(version_du_mois(periode.mois, EnTeteBulletin.objects.all()))
    aujourd_hui = timezone.localdate()
    for b in bulletins:
        contenu = pdf.produire(
            [contenu_du_bulletin(b, cloture.jours_mois)],
            periode.mois,
            en_tete,
            aujourd_hui,
            "" if officiel else pdf.PROVISOIRE,
        )
        yield Fichier(nom_fichier(periode.mois, b, officiel), contenu)


def nom_fichier(
    mois: date, bulletin: BulletinPaie | None, officiel: bool, double: bool = False
) -> str:
    """No name of a person in it (D23)."""
    suite = "-double-paie" if double else "" if officiel else "-provisoire"
    if bulletin is None:
        return f"bulletins-{mois:%Y-%m}{suite}.pdf"
    matricule = re.sub(r"[^A-Za-z0-9]+", "-", bulletin.matricule).strip("-")
    return f"bulletin-{mois:%Y-%m}-{matricule}{suite}.pdf"


def en_tete_de(version: EnTeteBulletin | None) -> pdf.EnTete:
    if version is None:
        return pdf.EnTete()
    return pdf.EnTete(version.adresse, lire_logo(version))


def lire_logo(version: EnTeteBulletin) -> bytes | None:
    if not version.logo:
        return None
    with version.logo.open() as fichier:
        return fichier.read()


def contenu_du_bulletin(b: BulletinPaie, jours_mois: int | None) -> pdf.Bulletin:
    par_nature: dict[str, list[LigneBulletin]] = {}
    for ligne in sorted(b.lignes.all(), key=lambda li: li.pk):  # the order saved (D8)
        par_nature.setdefault(ligne.nature, []).append(ligne)
    retenues = par_nature.get(NatureRubrique.RETENUE, [])
    cnss = [i for i, li in enumerate(retenues, 1) if li.rubrique.role == RoleRubrique.CNSS]

    def lignes(contenu: Iterable[LigneBulletin]) -> list[pdf.Ligne]:
        return [ligne_imprimee(li, jours_mois) for li in contenu]

    return pdf.Bulletin(
        nom=b.nom,
        matricule=b.matricule,
        numero_cnss=b.numero_cnss,
        classification=f"{b.grade_code} — {b.grade_nom}, échelon {b.echelon}",
        fonction=b.fonction,
        date_engagement=b.date_engagement,
        annees=b.annees,
        marie=b.epouse,
        enfants=b.enfants,
        gains=lignes(par_nature.get(NatureRubrique.GAIN, [])),
        retenues=lignes(retenues),
        avantages=lignes(par_nature.get(NatureRubrique.AVANTAGE_LEGAL, [])),
        base_imposable=b.base_cotisations,
        base_apres=max(cnss, default=0),
        total_brut=b.total_brut,
        total_retenues=b.total_retenues,
        total_avantages=b.avantages,
        net=b.net,
        decompte_final=b.decompte_id is not None,
    )


def ligne_imprimee(ligne: LigneBulletin, jours_mois: int | None) -> pdf.Ligne:
    """What was saved, in words and figures (D6). The amount is never computed again. An adjustment
    names its month (retroactive adjustments D15)."""
    fr, en = libelles(ligne)
    return pdf.Ligne(fr, en, _quantite(ligne), _taux(ligne, jours_mois), ligne.montant)


def libelles(ligne: LigneBulletin) -> tuple[str, str]:
    """In French and in English."""
    fr, en = ligne.libelle, ligne.libelle_en
    if ligne.est_rappel:
        fr, en = f"Rappel, {fr}", f"Adjustment, {en}"
    if ligne.reporte:
        if ligne.bulletin.decompte_id:  # there is no next pay (final settlement D12)
            fr, en = f"{fr}, reste dû par l'agent", f"{en}, still owed"
        else:
            fr, en = f"{fr}, reporté à la paie suivante", f"{en}, carried to the next pay"
    if ligne.mois:
        mois_fr, mois_en = pdf.mois_bilingue(ligne.mois)
        fr, en = f"{fr}, {mois_fr}", f"{en}, {mois_en}"
    if ligne.precision:
        bande = ligne.precision
        fr, en = f"{fr}, {bande.lower()}", f"{en}, {TRANCHES_EN.get(bande, bande).lower()}"
    if ligne.en_attente:
        fr, en = f"{fr} (en cours)", f"{en} (pending)"
    return fr, en


def _quantite(ligne: LigneBulletin) -> str:
    if ligne.jours is not None:
        return f"{ligne.jours} j / d"
    if ligne.quantite is None:
        return ""
    if ligne.precision:  # overtime
        return f"{nombre(ligne.quantite)} h"
    entiere = ligne.quantite == ligne.quantite.to_integral_value()
    if ligne.mensuel is not None:  # days of leave, by halves (final settlement D18)
        return f"{nombre(ligne.quantite, 0 if entiere else 1)} j / d"
    return nombre(ligne.quantite, 0 if entiere else 2)


def _taux(ligne: LigneBulletin, jours_mois: int | None) -> str:
    if ligne.mensuel is not None:
        # Four decimals: the rate × the days gives the amount, to the cent.
        return nombre(ligne.mensuel / Decimal(jours_mois), 4) if jours_mois else ""
    if ligne.taux_unitaire is not None:
        return nombre(ligne.taux_unitaire)
    if ligne.pret_id is not None:  # what is left to repay (advances and loans D16)
        return f"reste / left {nombre(ligne.reste)}"
    if ligne.taux is None:
        return ""
    taux = f"{_court(ligne.taux)}\xa0%"
    if ligne.precision:
        return f"+ {taux}"
    return f"{nombre(ligne.base)} × {taux}" if ligne.base is not None else taux


def _court(taux: Decimal) -> str:
    """« 5 », « 2,5 »."""
    return nombre(taux).rstrip("0").rstrip(",")
