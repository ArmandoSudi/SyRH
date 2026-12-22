"""The documents of a month: the registers, the returns (registers and returns D4 to D6, D10), then
what is withheld for each bank (bank loan deductions D13)."""

from dataclasses import dataclass

from django.core.exceptions import ValidationError

from . import etats
from .declarations import dresseur
from .double_paie import AVIS_DECLARATIONS, en_double
from .etats import Dresseur, Etat, Paye
from .models import Organisme, PeriodePaie

BANQUE_INCONNUE = "Choisissez une des banques dont les prêts ont été retenus ce mois-ci."


@dataclass(frozen=True)
class Modele:
    libelle: str
    fichier: str  # the name of its files, before the month
    dresser: Dresseur
    declaration: bool = False
    par_banque: bool = False  # dressed for one bank at a time


MODELES = {
    "livre": Modele("Livre de paie", "livre-de-paie", etats.livre),
    "journal": Modele("Journal de paie", "journal-de-paie", etats.journal),
    "recapitulatif": Modele(
        "Récapitulatif par rubrique et par service", "recapitulatif-de-paie", etats.recapitulatif
    ),
    **{
        o.value: Modele(f"Déclaration {o.label}", f"declaration-{o.value}", dresseur(o), True)
        for o in Organisme
    },
    "banques": Modele(
        "Retenues pour prêts bancaires",
        "retenues-prets-bancaires",
        etats.retenues_bancaires,
        par_banque=True,
    ),
}


def dresser(code: str, periode: PeriodePaie, banque: int | None = None) -> tuple[Etat, list]:
    """The document, and for a document by bank the banks it can be dressed for. Without a bank,
    the first one; a bank whose loans the month did not withhold is refused."""
    modele = MODELES[code]
    paye = Paye.lire(periode)
    banques, fichier = [], modele.fichier
    if modele.par_banque:
        banques = etats.preteurs(paye)
        choisie = next((b for b in banques if banque in (None, b.pk)), None)
        if banque is not None and choisie is None:
            raise ValidationError({"banque": [BANQUE_INCONNUE]})
        tableaux, avis = modele.dresser(paye, choisie)
        if choisie is not None:
            fichier = f"{fichier}-{choisie.code.lower()}"
    else:
        tableaux, avis = modele.dresser(paye)
    if en_double(paye.mois):
        avis = [AVIS_DECLARATIONS, *avis]  # parallel run D5
    etat = Etat(modele.libelle, fichier, paye.mois, paye.officiel, tableaux, avis)
    return etat, banques
