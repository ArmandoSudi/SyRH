# Advances and internal loans — requirements

Roadmap phase **6.15 Advances and internal loans**: a loan or an advance granted by the ARPTC is withheld from the
agent's pay each month, over the agreed number of months, until it is repaid.

Branch: `feature/advances-and-loans`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `REM-05` (manage advances, loans and their repayment in instalments), `REM-13` (a loan is one
  of the causes of a difference of pay), `REP-04` (take over the loans in progress).
- **`Q10`, answered on 14 December 2026**: an internal loan is granted by the ARPTC and withheld from the pay each month,
  over the agreed period, until it is fully repaid.
- **Already in place**: the item « Remboursement de prêt » (6.1), which nothing computes; the circuit of validation
  (2.11); the saved payslips (6.10); an advance taken back in one month, typed in « Éléments du mois » (6.21).
- **Missing**: nothing records a loan, nor what is left to repay.

## Scope

### In scope **(asked)**

1. **Recording a loan or an advance**: amount, first month, number of months, reason; validated by a superior.
2. **The monthly instalment**, withheld by SyRH as far as the net pay allows. What it could not bear is withheld after
   the last month.
3. **Three changes, each validated**: months suspended, an early repayment, the end of the deduction.
4. The payslip, « Calcul » and the control report show the instalment and what is left.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Paying the loan out to the agent | Outside SyRH, `Q63` |
| What an agent still owes when they leave | 6.16, final settlement. The page names them (D15) |
| A loan from a bank | 6.19 |
| Interest, ceilings, who is entitled to a loan | `Q63`. None is applied |
| Entering the loans in progress in bulk | The take-over of existing files. One by one, they are entered with what is left (D3) |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules,
each in one place in the code.

### The loan

- **D1 — A loan goes through the circuit (asked)**, as an operation « Prêt ou avance ». Saving it submits it at once. The
  superior of its author validates it; the Direction RH approves too only if it sets the rule of this kind.
- **D2 — Two kinds**: « Prêt », withheld under « Remboursement de prêt », and « Avance sur salaire », under a new item,
  « Remboursement d'avance ». They work the same way. The existing item « Avance sur salaire » stays as it is, for an
  amount typed for one month: changing it would alter the entries already made.
- **D3 — A loan is an amount, a first month and a number of months**, from 1 to 120, with a reason. The first month must
  not be submitted or closed yet. A loan already in progress is entered with what is left to repay.
- **D4 — The instalment is the amount / the number of months, rounded up to the cent.** The last one is what is left:
  1 000 over 3 months gives 333.34, 333.34 and 333.32.
- **D5 — A validated loan never changes.** A rejected one is corrected, which submits it again, or withdrawn.
- **D6 — Several loans at once are accepted.** The page shows what they take each month and the last net pay, so that
  whoever enters or validates a loan can judge.

### The deduction

- **D7 — What is left to repay** = the amount − what the payslips withheld − the validated repayments. It is never
  stored: it is read from the payslips of the closings submitted or validated. A rejected closing gives its
  instalments back.
- **D8 — Each month from the first one withholds the instalment**, or what is left when it is less, until nothing is
  left. A loan validated after its first month was closed starts with the next pay.
- **D9 — The net pay never falls below zero because of a loan (asked).** The loan comes last, after every other
  deduction, the adjustments and the CNSS catch-up. What could not be withheld lengthens the loan: the next months are
  not heavier.
- **D10 — Several loans**: the advances first, then the loans, the oldest first.
- **D11 — An agent not paid in the month** repays nothing that month. The loan waits for them.
- **D12 — A closed month computed again ignores the loans.** They are not part of what the month was due, so they never
  give an adjustment (6.14).

### The changes

- **D13 — Three changes of a validated loan (asked)**, each an operation « Changement d'un prêt » with a reason. One at a
  time per loan waits or is rejected.
  - **Suspension**: from a month, for 1 to 24 months, nothing is withheld. The loan ends that much later.
  - **Early repayment**: an amount received outside the pay, with its date, at most what is left. The instalment stays
    the same and the loan ends sooner.
  - **End of the deduction**: what is left is no longer withheld. For a loan entered by mistake, or given up by the
    ARPTC.
- **D14 — A change counts from its validation**, for the months not yet submitted. Its validation is refused when it no
  longer makes sense: a repayment above what is left, a suspension whose months are all submitted, a loan already
  repaid.

### What is shown

- **D15 — « Paie › Prêts et avances »**: each loan with what was withheld, repaid and is left, its state, the month it
  should end, and its history. The agents no longer in service who still owe are marked.
- **D16 — The payslip** prints the instalment and, under « Taux, base », what is left after it.
- **D17 — « Calcul »** gives the total of the loans and, for an agent, each loan with its instalment and what is left; it
  says when it is suspended or cut to the net pay.
- **D18 — The control report has a cause « Prêt ou avance »**: first instalment, last one, suspended, cut, repaid. It is
  never an anomaly: every loan was validated.

### Access

- **D19 — Rémunération and its chef** enter loans and changes; the Direction RH reads. Nobody else sees anything.
  « Validations » shows the amounts only to those who open Paie.
- **D20 — Everything is in the audit log.** The module is Paie.
- **D21 — The number of queries is fixed**, whatever the number of agents and of loans.

## Findings

- **Demo data**: a loan of 900.00 over 3 months, entered, validated, suspended in January and repaid by 300.00, gave
  300.00 in December, nothing in January, 300.00 in February and nothing in March. The payslips print the net pay of
  « Calcul » and what is left, 0.00 on the last one. An advance of 900.00 on a net pay of 814.22 left 0.00 to pay and
  85.78 for the next month.
- **Volume**, 497 loans over six closed months: « Prêts et avances » in 0.15 s, « Calcul » in 0.70 s (0.68 without
  the loans), the submissions in 1.3 to 5.4 s. What is left is the amount less what was withheld for every loan, and
  no net pay is negative.
- **In the ten minutes after a closing**, « Calcul » took 4.7 s, above the limit of 3: the closed months are looked
  at again, as in 6.14. The loans add nothing to it.
- **Migration**: the 680 payslip lines of the scratch database are unchanged, and its two closed months read the same
  as with the code of `main`, agent by agent.
- **A recorded advance has its own item**, « Remboursement d'avance » (`REM-AVA`), not « Avance sur salaire » (`AVA`),
  which stays for the amounts typed by hand. One item cannot be both typed and computed.

## To confirm with the ARPTC

- **`Q63` — Loans and advances.** Who may have one, up to what amount or share of the pay, and can there be several at
  once? Is there interest? Must the Direction RH approve each one? How is the money paid out? What happens to what is
  left when the agent leaves or dies?

## Risks

- **A loan can take the whole net pay**: no ceiling is applied until `Q63`. The form shows the last net pay.
- **The money paid out is not checked**: SyRH withholds a validated loan even if the agent never received it.
- **An advance typed by hand and recorded as a loan too** would be withheld twice. The guide says which to use.
