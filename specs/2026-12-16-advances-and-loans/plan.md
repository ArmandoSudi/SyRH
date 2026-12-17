# Advances and internal loans — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Loans and their validation

1. `TypeOperation.PRET` and `CHANGEMENT_PRET`, their approval rules (off).
2. Models `Pret` and `ChangementPret`; role and item « Remboursement d'avance » (D2); `LigneBulletin.pret` and `reste`
   (D7, D16); the right `paie.saisir_prets`.
3. `prets.py`: what is left, the instalment, entering, correcting, withdrawing, the checks of the circuit (D1 to D8, D13,
   D14).

## 2. The deduction

1. `prestation.py`: the loans last, as far as the net pay allows (D9 to D12).
2. The saved lines, the closed months computed again, the payslip PDF (D12, D16).
3. The control report: the cause « Prêt ou avance » (D18).
4. API: `/api/paie/prets/`, « Calcul », « Validations » (D15, D17, D19).

## 3. Screens

1. « Paie › Prêts et avances »: the list, the entry, the changes, the history.
2. « Calcul », « État de contrôle » and « Validations ».

## 4. Demo data, guide and wrap-up

1. `create_demo_prets`: a loan in progress, an advance, a suspension, a loan to validate. Run twice, it changes nothing.
2. User guide with screenshots, `Q63`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
