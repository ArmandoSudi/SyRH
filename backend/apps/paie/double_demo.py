"""The fictitious official payroll of the demo commands (parallel run plan 4.1): SyRH's own figures
of the month, a CNSS rounded up, the seniority bonus by another rule, an agent left out."""

from decimal import Decimal

from .double_comparaison import lire_syrh
from .double_exemple import exemple
from .double_fichier import NET, rubriques
from .models import PeriodePaie, RoleRubrique

CENT = Decimal("0.01")
# The bonus a tenth lower, as if by another scale.
AUTRE_REGLE = Decimal("0.90")
R = RoleRubrique


def paie_officielle(periode: PeriodePaie, absent: bool = True, erreurs: bool = False) -> bytes:
    """The filled template. With `absent`, the last agent by name is not in it; with `erreurs`, it
    is refused: a net that does not add up and an unknown matricule."""
    codes = {r.role: r.code for r in rubriques(periode.mois) if r.role}
    payes = sorted(
        lire_syrh(periode, None).payes.values(), key=lambda p: (p.nom, p.matricule), reverse=True
    )
    changements: dict[str, dict] = {}
    for paye in payes:
        prime = paye.postes.get(R.ANCIENNETE)
        if prime is not None and prime.montant:
            montant = (prime.montant * AUTRE_REGLE).quantize(CENT)
            changements[paye.matricule] = {codes[R.ANCIENNETE]: montant}
    arrondi = next(p for p in reversed(payes) if p.postes[R.CNSS].montant)
    changements.setdefault(arrondi.matricule, {})[codes[R.CNSS]] = (
        arrondi.postes[R.CNSS].montant + CENT
    )
    sans, ajouts = (payes[0].matricule,) if absent else (), {}
    if erreurs:
        changements[payes[1].matricule] = {
            **changements.get(payes[1].matricule, {}), NET: payes[1].net + 100,
        }  # fmt: skip
        ajouts = {"ARPTC/9999/2020": {codes[R.SALAIRE_BASE]: Decimal("500.00")}}
    return exemple(periode, changements, sans, ajouts)
