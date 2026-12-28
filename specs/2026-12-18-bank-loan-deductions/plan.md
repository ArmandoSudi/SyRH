# Bank loan deductions — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The bank loan and its validation

1. `NaturePret.BANCAIRE` with its role `pret_bancaire`; on `Pret`, the lending bank, the cause, the bank's reference and
   the letter, with the constraints of each kind (D1 to D5).
2. `prets.py`: entering, correcting and withdrawing a bank loan, the letter, the checks of the circuit: exit by death,
   bank of the latest account, months (D3 to D7).
3. API: the fields of a bank loan in `/api/paie/prets/`, the download of the letter; « Validations » (D19, D20).

## 2. Its deduction in the pay

1. `prets.Prets`: the order advances, loans, bank loans, then the oldest; the item `PRET-BQ` (D8).
2. The final settlement withholds it in full (D9); the closed months computed again ignore it (D12).
3. The payslip PDF, « Calcul » and the control report (D17, D18).

## 3. Screens and the statement to the bank

1. `etats.py`: the document « Retenues pour prêts bancaires » for one bank, its PDF and Excel (D13 to D15).
2. « Prêts et avances »: the kind « Prêt bancaire » in the form, with the bank, the cause and the letter; the list and
   the detail (D16).
3. « États et déclarations »: the new document and its choice of bank; « Validations » (D19).

## 4. Demo data, guide and wrap-up

1. `create_demo_prets`: a bank loan after a change of bank, one after a death with its final settlement. Run twice, it
   changes nothing.
2. User guide with screenshots, `Q42`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
