"""The seven documents of a month: the registers, then the returns (registers and returns D4 to D6,
D10)."""

from dataclasses import dataclass

from . import etats
from .declarations import dresseur
from .etats import Dresseur, Etat, Paye
from .models import Organisme, PeriodePaie


@dataclass(frozen=True)
class Modele:
    libelle: str
    fichier: str  # the name of its files, before the month
    dresser: Dresseur
    declaration: bool = False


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
}


def dresser(code: str, periode: PeriodePaie) -> Etat:
    modele = MODELES[code]
    paye = Paye.lire(periode)
    tableaux, avis = modele.dresser(paye)
    return Etat(modele.libelle, modele.fichier, paye.mois, paye.officiel, tableaux, avis)
