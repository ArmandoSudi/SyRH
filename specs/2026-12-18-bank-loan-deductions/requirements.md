# Bank loan deductions — requirements

Roadmap phase **6.19 Bank loan deductions**: when an agent dies before repaying a bank loan, or changes the bank that
receives their pay, SyRH withholds what remains due from their pay, and the ARPTC pays it to the bank.

Branch: `feature/bank-loan-deductions`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `REM-05` (loans and their repayment), `REM-08` (final settlement), `REM-13` (a loan is a cause
  of a difference of pay).
- **Fixed rule, 14 December 2026** (`missions.md`): when an agent dies before repaying a bank loan, or changes the bank
  that receives their pay, SyRH deducts what remains due from their pay and the ARPTC pays the bank directly.
- **`Q42`, open**: after a death, is what remains due withheld on the final settlement? After a change of bank, at once or
  by instalments, and on which proof? Working rule until it is answered: the final settlement for a death; the bank's
  instalments for a change of bank, on the bank's letter.
- **Already in place**: the item « Retenue pour prêt bancaire » (`PRET-BQ`, role `pret_bancaire`, 6.1), which nothing
  computes; the loans and advances of the ARPTC with their changes (6.15), withheld in full with a final settlement
  (6.16); the registers and returns, provisional until the closing is approved (6.17).
- **Missing**: nothing records what an agent owes a bank, nor tells the ARPTC what to pay each bank.

## Scope

### In scope **(asked)**

1. **A third kind of loan**, « Prêt bancaire », in « Paie › Prêts et avances »: the lending bank, the cause (death or
   change of bank), what remains due, the bank's letter attached; validated by a superior.
2. **Its deduction**: after a change of bank, the bank's monthly instalment; after a death, everything, with the final
   settlement. Always within the net pay.
3. **The three changes of a loan** (suspension, early repayment, end of the deduction) apply to it.
4. **A statement per lending bank and per month** of what was withheld for it, in PDF and in Excel, in « États et
   déclarations ». It is what the ARPTC pays the bank.
5. The payslip, « Calcul », the control report and the final settlement show it as they show the loans.
6. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Paying the bank | Outside SyRH: the statement says how much, the ARPTC pays it (`Q42`) |
| A bank loan of an agent who stays at the same bank | The bank withholds it from the account itself; SyRH refuses it (D6) |
| Interest, penalties, the bank's own schedule | The bank's figures are entered as they are; SyRH computes none |
| What the net pay could not bear after a death | Told as « reste dû », as for the loans (6.16 D12); settled outside SyRH |
| A transfer file to the bank | `Q42`. The statement is in PDF and Excel; the transfer files stay those of the agents |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-18. The others are working rules, each in
one place in the code.

### The loan

- **D1 — A third kind of loan (asked)**: « Prêt bancaire », beside « Avance sur salaire » and « Prêt ». It goes through
  the circuit as an operation « Prêt ou avance », like the others: saving submits it, the superior of its author
  validates it, the Direction RH approves too only if it sets the rule of this kind. A validated one never changes.
- **D2 — Its fields**: the lending bank (an open bank of « Banques »), the cause, what remains due on the bank's letter,
  the bank's reference of the loan (optional, up to 50 characters), and a reason.
- **D3 — The bank's letter is attached**, a PDF, JPEG or PNG under the size limit of the agents' documents. Without it the
  loan cannot be saved. It is a pay document: kept with the loan, seen by those who see the loan, never in the agent's
  file. Correcting a rejected loan can replace it.
- **D4 — After a change of bank**: a first month not yet submitted, and a number of months from 1 to 120. The instalment
  is what remains due / the number of months, rounded up to the cent, as for a loan (6.15 D4). The agent must be in
  service.
- **D5 — After a death**: no months are asked. The agent must have a validated exit by death. The whole amount is
  withheld with their final settlement (D9).
- **D6 — Not at the bank that pays them**: after a change of bank, the agent's latest account, validated or waiting,
  must be at another bank than the lending one. Otherwise the loan is refused: the bank withholds it itself.
- **D7 — Several loans at once are accepted**, of the ARPTC and of banks, as in 6.15 D6.

### The deduction

- **D8 — Withheld under « Retenue pour prêt bancaire »**, after every other deduction, the adjustments, the CNSS to catch
  up, the advances and the ARPTC's loans (6.15 D9, D10): the ARPTC recovers its own money first. Between banks, the
  oldest loan first. The net pay never falls below zero; what it could not bear lengthens the loan.
- **D9 — With a final settlement, all that is left is withheld**, as for the ARPTC's loans (6.16 D11). What the net pay
  could not bear is told as « reste dû par l'agent ».
- **D10 — What is left is never stored**: the amount − what the payslips withheld − the validated repayments, read as in
  6.15 D7. A rejected closing gives its deductions back.
- **D11 — The three changes of 6.15 apply**, each validated: suspension (the bank grants a delay), early repayment (the
  agent paid the bank directly, on the bank's letter), end of the deduction (the bank says the loan is settled).
- **D12 — A closed month computed again ignores it** (6.15 D12).

### The statement to the bank

- **D13 — « Retenues pour prêts bancaires »**, a document of « États et déclarations » (6.17), for a month submitted or
  closed, **for one lending bank at a time**: a bank sees only its own borrowers. A row per loan: matricule, name, the
  bank's reference, cause, what was withheld that month, what is left after it. The total is what the ARPTC pays the
  bank.
- **D14 — Read from the saved payslips**, like the other documents: « PROVISOIRE » until the closing is approved, and the
  same figures afterwards. A bank with nothing withheld that month has no statement.
- **D15 — PDF and Excel**, made as the other documents of 6.17: values only, no formulas, the header of the payslip.

### What is shown

- **D16 — « Prêts et avances »** lists the bank loans with the others, with their bank and cause, and lets the letter be
  downloaded. The filter by kind includes them.
- **D17 — The payslip, « Calcul » and the final settlement** show the deduction and what is left, as for a loan (6.15
  D16, D17; 6.16 D17, D18).
- **D18 — The control report** counts it under the cause « Prêt ou avance », never an anomaly.
- **D19 — « Validations »** shows the bank, the cause and the amount, and the letter, to those who open Paie only.

### Access

- **D20 — Rémunération and its chef** enter bank loans and their changes, and read the statements; the Direction RH reads
  both. Nobody else sees anything, the letter included.
- **D21 — Everything is in the audit log**, the module is Paie. The letter is never in the log, only its name.
- **D22 — The number of queries is fixed**, whatever the number of agents, loans and banks.

## Findings

Found while building, on 2026-12-18.

- **The control report took a bank loan for « écart sans cause »**: it knew only the roles of the advances and the
  ARPTC's loans. It now reads the role from the loan's nature, so a fourth kind would not be missed the same way.
- **The demo agent of the change of bank is paid by CEQ**, so the demo lends from BIK: the command takes the first open
  bank, in an order of preference, that does not pay the agent, as D6 requires.
- **A letter named after the bank's reference lost what came before the « / »**: the demo now names it with « - ».
- **The amount's label, « Reste dû selon la banque (USD) », ran over two lines** beside the months and pushed its field
  out of line; it reads « Reste dû (USD) » in the row of three, with the letter said just above.
- **Walkthrough**, on the demo data: entry refused without an agent, then saved with a letter; the letter opened from
  « Validations » (PDF, 200) and validated; the instalment read in « Calcul »; the settlement of the deceased agent
  withholding all 850.00 she owes BIK (net 473.14); the closing submitted, BIK's statement « PROVISOIRE », then the
  same figures once approved, in PDF and Excel without formulas; the payslips printing the three deductions with what
  is left. The Direction RH reads without a button to add or change; the Auditeur and Gestion de carrière get 403,
  the letter included. No horizontal scroll at 1280 and 390 px, in both themes. To close December, its statement had
  to be validated, Mulongo given a grade and the demo's anomaly justified, as the demo intends.
- **Volume**, 500 agents, six closed months, 199 ARPTC loans and 100 bank loans over 5 banks: « Prêts et avances » in
  0.33 s, « Calcul » in 0.70 s (4.8 s in the ten minutes after a closing, as in 6.14 to 6.16), each bank's statement
  in 0.25 s at most on screen, in PDF and in Excel, with 8 queries whatever the bank; the submissions in 1.4 to 5.7 s.
  No bank was withheld more than its loan, and no net pay is negative.
- **Migration**: the 348 payslip lines and the 38 payslips of demo data made by `main` are unchanged; a second
  `migrate` changes nothing. The demo commands then add the bank loan of the change of bank, and nothing the second
  time. The death's loan comes only with a new death, as `create_demo_decomptes` creates it right after.

## To confirm with the ARPTC

- **`Q42` — Bank loan deductions.** After a death, is what remains due withheld on the final settlement? After a change of
  bank, at once or by instalments? On which proof? How does the ARPTC pay the bank, and what statement does the bank
  expect?

## Risks

- **The letter is not read by SyRH**: a wrong amount entered and validated is withheld. Whoever validates opens the letter.
- **A death without a final settlement withholds nothing**: the page « Décomptes finals » lists the exits to settle,
  with what is left of every loan.
- **A loan from the bank that keeps paying the agent** is refused (D6); an account changed back to the lending bank later
  is not checked again.
