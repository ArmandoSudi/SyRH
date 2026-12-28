# Final settlement — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The décompte and its validation

1. `TypeOperation.DECOMPTE_FINAL` and its approval rule (off).
2. Models `DecompteFinal` and `LigneDecompte`; the role and the item « Indemnité de congé non pris », the items
   « Indemnité de préavis » and « Indemnité de fin de service »; the right `paie.saisir_decomptes`.
3. `decomptes.py`: the exits to settle, the days proposed, entering, correcting, withdrawing, cancelling, the checks of
   the circuit (D1 to D6).

## 2. Its payment in the month

1. `prestation.py`: the lines of the décompte, the agents with no day in service, the loans in full (D7 to D13).
2. The saved payslip, the closed months computed again, the payslip PDF (D13, D18).
3. The control report (D19) and the bank transfer after a death (D15).
4. API: `/api/paie/decomptes/` with the estimate, « Calcul », « Validations » (D16, D17, D20).

## 3. Screens

1. « Paie › Décomptes finals »: the list, the entry with its estimate, the detail.
2. « Calcul », « État de contrôle » and « Validations ».

## 4. Demo data, guide and wrap-up

1. `create_demo_decomptes`: one to pay, one to validate, an exit to settle. Run twice, it changes nothing.
2. User guide with screenshots, `Q64`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
