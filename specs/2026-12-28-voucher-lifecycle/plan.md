# Voucher lifecycle — plan

Three groups, one commit each, its tests passing. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The status and its two events

1. `UtilisationBon` and `AnnulationBon`, their constraints and rights (D4 to D7, D12, D13).
2. `avec_statut(jour)` and the services `utiliser`, `retirer_utilisation`, `annuler` (D1 to D8).
3. The vouchers whose right has ended (D10); the alert type and its calculator (D11).
4. API: status in the list and its filter, the actions, the vouchers to review.

## 2. The screens

1. Status in the list, the filter, the notice (D14).
2. The card: use, cancellation, actions; the check's warnings (D9).

## 3. Demo data, guide and wrap-up

1. `create_demo_bons` (D15), user guide with screenshots, role matrix, `tech-stack.md`, `Q68`, roadmap.
2. Every check of [`validation.md`](validation.md), the findings, the changelog.
