# Care vouchers — plan

Four groups, one commit each, its tests passing. **(asked)** Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. The voucher and who may receive one

1. `TypeSoin` with its first rows, and the validity parameter (D11, D12).
2. `BonDeSoins`, its constraints and French messages, the names it keeps (D1, D3 to D5).
3. The number, given under a lock (D2).
4. The rules on a day, each refusal with its reason, and the last day of validity (D6 to D10, D13).
5. API: the beneficiaries of an agent on a day, issuing, the list by page with its filters, the care types; rights and
   audit (D19, D21, D23).

## 2. The emergency and its circuit

1. The day of the care and the reason, with their constraints (D14).
2. The operation « Bon d'urgence », its approval rule, its checks at submission and validation (D15, D16).
3. Correction and new submission after a rejection (D16).
4. The one reading of the vouchers that count (D18).
5. The operation closed to those outside Social, in the API and in the audit log (D20 to D22).

## 3. The screens

1. « Bons de soins »: the list, its filters, the card (D23, D26).
2. « Nouveau bon »: the agent, the beneficiary, the provider, the care type, the last day (D24).
3. « Bon d'urgence », its state, its correction; its line in « Validations » (D25, D26).
4. The care types; no writing button for the Direction RH (D11, D19).

## 4. Demo data, guide and wrap-up

1. `create_demo_bons` (D27).
2. User guide with screenshots, role matrix, `tech-stack.md`, circuits table, `Q68`, roadmap (D28).
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
