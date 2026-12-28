# Invoice entry and import — plan

Three groups, one commit each, its tests passing. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The invoice, its lines and the file

1. `FactureSoins` and `LigneFacture`, constraints, rights, audit (D1 to D5, D8 to D10).
2. `apps/social/factures.py`, the only writer; `factures_fichier.py`, the template and its reading (D6, D7).
3. API: list, card, lines, import, template, cancellation.

## 2. The screens

1. « Factures »: the list, a new invoice, by hand or from a file (D11).
2. An invoice: its card, its lines, their correction, a new import, the cancellation.

## 3. Demo data, guide and wrap-up

1. `create_demo_factures` (D12), user guide with screenshots, role matrix, `tech-stack.md`, `Q70`, roadmap.
2. Every check of [`validation.md`](validation.md), the findings, the changelog.
