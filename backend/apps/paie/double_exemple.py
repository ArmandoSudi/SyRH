"""A filled template of the official figures, made from SyRH's own ones with the changes asked: for
the demo data and the tests (parallel run, specs/2026-12-22-parallel-run). The application itself
never puts a figure of SyRH in the template (D6)."""

from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from .double_comparaison import agents_du_mois, lire_syrh
from .double_fichier import AUTRES_GAINS, AUTRES_RETENUES, NET, modele, rubriques, titre
from .models import NatureRubrique, PeriodePaie
from .tarifs import cle

ZERO = Decimal("0.00")


def exemple(
    periode: PeriodePaie,
    changements: dict[str, dict] | None = None,
    sans: tuple[str, ...] = (),
    ajouts: dict[str, dict] | None = None,
) -> bytes:
    """`changements`: by matricule, the amounts that replace SyRH's, by code of item or by title of
    a fixed column; `sans`: the matricules left out; `ajouts`: the rows SyRH does not have. The
    net follows the items unless it is given."""
    changements, ajouts = changements or {}, ajouts or {}
    choisies = rubriques(periode.mois)
    montants: dict[str, dict] = {}
    for paye in lire_syrh(periode, None).payes.values():
        montants[paye.matricule] = {
            r.code: paye.postes[cle(r)].montant for r in choisies if cle(r) in paye.postes
        }
    agents = [a for a in agents_du_mois(periode) if a[0] not in sans]
    agents += [(matricule, "") for matricule in ajouts]
    wb = load_workbook(BytesIO(modele(periode.mois, agents)))
    ws = wb.worksheets[0]
    positions = {c.value: c.column for c in ws[1]}
    for ligne, (matricule, _) in enumerate(agents, start=2):
        valeurs = {
            **montants.get(matricule, {}),
            **changements.get(matricule, {}),
            **ajouts.get(matricule, {}),
        }
        valeurs = {k: v if isinstance(v, Decimal) else Decimal(str(v)) for k, v in valeurs.items()}
        net = valeurs.get(AUTRES_GAINS, ZERO) - valeurs.get(AUTRES_RETENUES, ZERO)
        for r in choisies:
            if (montant := valeurs.get(r.code)) is None:
                continue
            ws.cell(row=ligne, column=positions[titre(r)], value=montant)
            net += -montant if r.nature == NatureRubrique.RETENUE else montant
        for nom in (AUTRES_GAINS, AUTRES_RETENUES):
            if nom in valeurs:
                ws.cell(row=ligne, column=positions[nom], value=valeurs[nom])
        ws.cell(row=ligne, column=positions[NET], value=valeurs.get(NET, net))
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
