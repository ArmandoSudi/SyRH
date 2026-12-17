# Final settlement — requirements

Roadmap phase **6.16 Final settlement** (« Décompte final »): when an agent leaves, what the ARPTC still owes them is
paid, and what they still owe is withheld, with a monthly pay.

Branch: `feature/final-settlement`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `REM-08` (compute the final settlement of an agent who leaves), `CAR-17` (its elements: the
  part of the month worked, the leave not taken, the indemnities due), section 2.2 (on a death, to the heirs).
- **Already in place**: the exit, validated and approved (3.6), with the dependants on the date of a death; the balance of
  leave on any day (5.3); the pay of the last month, cut to the days worked (6.4); the adjustments (6.14) and the loans
  (6.15), whose pages name the agents gone with something due or owed.
- **Missing**: an agent with no day in service in a month is not paid that month. Nothing settles them.

## Scope

### In scope **(asked)**

1. **The décompte final** of an agent whose exit is validated: days of leave to pay, indemnities and other amounts, each
   with its reason; validated by a superior.
2. **Its payment with the monthly pay**: that of the month of the exit, or the next one when that month is closed. Same
   payslip, closing, control report and bank transfer.
3. **Every debt withheld as far as the net pay allows**: trop-perçu, CNSS to catch up, all that is left of the loans. What
   remains is shown as owed.
4. **After a death**: the pay is left out of the bank transfer, with the heirs named.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| How much each indemnity is, and who is entitled to it | `Q64`. Typed, with a reason |
| The exit documents (attestation, certificat de fin de service) | 9.1 |
| What is left of a bank loan after a death | 6.19 |
| How the heirs are paid, and the share of each | `Q64`. Outside SyRH |
| Recovering what an agent still owes once settled | Outside SyRH; a loan takes a « Remboursement anticipé » (6.15) |
| The end of an internship or of a day labourer's engagement | They are not in the monthly pay |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-17. The others are working rules, each in
one place in the code.

### The décompte

- **D1 — A décompte goes through the circuit (asked)**, as an operation « Décompte final ». Saving it submits it at
  once. The superior of its author validates it; the Direction RH approves too only if it sets the rule of this kind.
  It approves the exit before, and the closing after.
- **D2 — It needs a validated exit**, past or to come. The end of a contract alone is not an exit: record the exit first.
- **D3 — Days of leave**: SyRH proposes the balance on the last day of service, or zero when it is negative. Rémunération
  can change it, by half days, and then says why. The balance read is kept; if it changes before the validation, the
  validation is refused.
- **D4 — Other lines**: any open item typed as an amount, with its amount and its reason: an indemnity (gain), or a
  deduction such as equipment not returned. An item appears once.
- **D5 — A validated décompte never changes.** A rejected one is corrected, which submits it again, or withdrawn. One
  validated but not paid can be cancelled, with a reason; a new one is then entered.
- **D6 — One at a time.** Once it is paid, another one can be entered, for what was forgotten: the days already paid are
  taken off the days proposed.

### The payment

- **D7 — With the first month not closed, from that of the exit on (asked).** A décompte validated after the closing of
  its month was submitted goes to the next one. It counts as paid once the closing that holds it is submitted; a rejected
  closing gives it back.
- **D8 — An agent with no day in service is then on the month**, with 0 day: no salary, no benefit, no contribution. Their
  grade, unit and seniority are those of the last day of service.
- **D9 — The leave is paid at the monthly base salary / 26 per day**, at the grade and the scale of the last day of
  service: days × salary / 26, rounded once. 26 is the number of days of pay of the parameters.
- **D10 — The leave and the typed lines bear no CNSS, IPR nor union dues**: these are on the base salary alone (`Q56`).
- **D11 — Every debt, in the order of the pay**: the deductions of the month and of the décompte, the adjustments and the
  trop-perçu (6.14), the CNSS to catch up (6.10), then the loans: **all that is left of each**, suspended or not, begun
  or not.
- **D12 — The net pay is never below zero.** What it cannot bear is told as « reste dû par l'agent ». A typed deduction
  larger than the pay is refused at the entry, as it would stop the closing.
- **D13 — A closed month computed again ignores the décompte**: it is not what the month was due, so it never gives an
  adjustment.
- **D14 — Nothing stops the closing.** « Calcul » still names the agents gone with adjustments due or owed (6.14), and the
  page « Décomptes finals » lists every exit not settled, with what is left of the loans.

### After a death

- **D15 — The pay of an agent who died is not put in a transfer order**, from the validation of the exit: « Agent
  décédé : à payer aux ayants droit », with the dependants on the date of the death. This holds for the last months of
  salary not transferred yet.

### What is shown

- **D16 — « Paie › Décomptes finals »**: the exits to settle and the décomptes, with their state: to prepare, in
  validation, rejected, to pay with a month, paid, cancelled.
- **D17 — An estimate before saving**: the whole pay of the month with this décompte, by the engine itself: lines, debts
  withheld, net pay, what remains owed.
- **D18 — The payslip** names the settlement under its title: « Décompte final / Final settlement », the reason of the
  exit is not printed. Leave is printed in days, each loan with what is left.
- **D19 — The control report has a cause « Décompte final »**, never an anomaly: it was validated. An agent paid for it
  alone is not an entry without an event, nor the month after an exit without one.

### Access

- **D20 — Rémunération and its chef** prepare décomptes; the Direction RH reads. Nobody else sees anything.
  « Validations » shows the amounts only to those who open Paie.
- **D21 — Everything is in the audit log.** The module is Paie.
- **D22 — The number of queries of the pages is fixed**, whatever the number of exits.

## Findings

Found while building, on 2026-12-17.

- **An agent with no day in service keeps the lines of the contributions, at zero**: « Calcul » and the closing add the
  amounts item by item, and expect the same items for everyone.
- **What an agent in service typed as « Avance sur salaire » for the month and a line of the décompte with the same item**
  are two lines of the payslip: each has its own reason.
- **A late absence reaches the pay once its statement is validated** (6.14). Prepare the décompte after it, or the
  estimate does not show the trop-perçu; the pay withholds it either way.
- **An exit with nothing due nor owed** stays « À préparer » until an empty décompte is validated. Its payslip is of zero
  and it is left out of the transfer.
- **Exits from before the first month of pay** are hidden until one asks for them: they were settled before SyRH.
- **Volume**, with 500 agents, six closed months, 497 loans and 50 décomptes, 25 of them with 0 day: « Décomptes
  finals » in 0.1 s, « Calcul » in 0.8 s, an estimate in 0.2 s, the submissions in 1.3 to 5.5 s. The lines of the 3,497
  payslips add up to their net pay, none is negative, and January gives no adjustment nor anomaly because of a décompte.
- **In the ten minutes after a closing**, « Calcul » took 4.6 s, as in 6.14 and 6.15.
- **Migration**: the 680 payslip lines and the 78 payslips of the scratch database are unchanged.

## To confirm with the ARPTC

- **`Q64` — Final settlement.** Is a day of leave worth 1/26 of the base salary, or of the base salary with the housing
  and the transport? Are days taken beyond the balance withheld? Which indemnities are due for each reason of exit, and how
  much? Do they bear the CNSS or the IPR? How are the heirs paid, and on which document? How is recovered what an agent
  still owes?

## Risks

- **The amounts of the indemnities are typed**: SyRH does not check them against a rule until `Q64`.
- **Leave planned after the exit** still counts as taken in its year: it lowers the balance proposed. Cancel it first, or
  correct the days with a reason.
- **An exit corrected in Django admin after the payment** changes the last month, so it gives an adjustment: a new
  décompte settles it.
