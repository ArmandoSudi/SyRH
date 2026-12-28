# Invoice control — plan

Three groups, one commit each, its tests passing. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The control and the status « Facturé »

1. `LigneFacture` reads the numbers of vouchers in one form (D2), with an index. `LecteurDePrix` in `tarifs.py` (D12).
2. `apps/social/controle.py`: the anomalies and the amounts (D3 to D8).
3. `StatutBon.FACTURE` in `avec_statut()`, and the refusals of D9.
4. API: `/factures/<id>/controle/`, its Excel file.

## 2. The screens

1. « Contrôle » on an invoice (D10); « Facturé » in « Bons de soins ».

## 3. Guide and wrap-up

1. User guide with screenshots, role matrix, `tech-stack.md`, `Q71`, roadmap.
2. Every check of [`validation.md`](validation.md), the findings, the changelog.
