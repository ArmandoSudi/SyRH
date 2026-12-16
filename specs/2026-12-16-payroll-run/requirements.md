# Payroll run — requirements

Roadmap phase **6.10 Payroll run**: submitting the closing of a month computes every agent and saves the
figures, which then no longer move. Until then, « Calcul » is the simulation. The phase also withholds the CNSS
that was not taken while an agent's affiliation was pending.

Branch: `feature/payroll-run`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-09`: simulate the pay before the closing, for one agent or for all.
  - `REM-10`: the pay goes through the circuit, then is closed. A closed pay is never changed; a correction
    goes through the next month.
  - `REM-03`: the agent's CNSS share is zero while the affiliation is pending, then regularised.
  - `REM-31`: the payslip of a closed month is printed again identically, even if the scales or the agent's
    file have changed since.
- **Already in place**:
  - `prestation.calculer()` gives the whole pay of a month, live, for one agent or all (6.4 to 6.9, 6.21);
  - « Paie › Calcul » shows it for a month that is not closed, so `REM-09` is mostly there;
  - the closing goes through the circuit (6.3), and waits for the month's statement (6.9);
  - `periodes.verifier_modifiable()`, the lock of a month submitted or closed.
- **Missing**:
  - nothing is saved: a closed month has no figures, and « Calcul » refuses to show it;
  - a month with agents « À compléter » can be closed;
  - a scale or an item already used for a closed month can still be corrected in place. Phases 6.1 (D8) and 6.2
    (D3) left this check to this phase;
  - the CNSS of the pending months is never taken back.

## Scope

### In scope **(asked)**

1. **The figures saved at the submission** of the closing, for every agent, and refused while one is
   « À compléter ».
2. **The saved months in « Calcul »** and « Périodes »; « Calcul » as the simulation until then.
3. **The CNSS catch-up**, in one go, from the saved months.
4. **The lock of the scales and items** that a saved month used.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| A button that runs and saves the calculation apart from the submission **(asked)** | Not planned: the live calculation does it |
| The payslip | Phase 6.11, from the saved lines |
| Comparing two months, and blocking the closing on an unexplained variance | Phase 6.12 |
| The bank account and the bank file | Phase 6.13 |
| Paying the corrections of earlier months, a change entered after the submission included | Phase 6.14 |
| What an agent who leaves still owes to the CNSS | Phase 6.16 |
| Registers and exports of the saved months | Phase 6.17 |
| Figures for the months closed before this phase | None: they were never computed as closed |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules,
each in one place in the code.

### Saving the figures

- **D1 — At the submission (asked).** « Soumettre la clôture » computes every agent with a day in service in the
  month and saves the result, in one transaction with the closing and under the month's lock. All or nothing.
- **D2 — Refused while an agent is « À compléter ».** The message gives how many, and names the first five by
  matricule. An employer share without a rate stops nobody (6.8 D13). Neither do overtime nor entries of an
  agent with no day in service: the page goes on naming them (6.9 D7, 6.21 D25).
- **D3 — What the circuit approves is what is saved.** Validation and approval compute nothing again. A change
  made in a file, a scale or an absence after the submission does not move the month.
- **D4 — A rejection opens the month again.** « Calcul » is live again, and the next submission saves new
  figures. Those of the rejected submission are kept with it, and count nowhere.
- **D5 — A closing submitted before this phase** and still in the circuit has no figures: its validation and
  its approval are refused, and the message says to reject it and submit again.

### What is saved

- **D6 — `BulletinPaie`**: one per agent and submission, with what the payslip shows and could change later:
  - matricule, name, CNSS number or pending, hiring date, years of seniority;
  - grade, echelon, function and unit on the last day in service of the month;
  - the wife and the number of children counted;
  - days due, gross total, benefits, deductions, net pay and the base of the contributions.
- **D7 — `LigneBulletin`**: one per line of the payslip, with the item, its two labels, its nature and its order
  that day, the days, hours or quantity, the rate or base, and the amount. A month cut by a change of grade gives
  a line per amount. A line at zero is not saved (`REM-30`), except a pending CNSS.
- **D8 — The lines give the totals.** For each agent, the gains add up to the gross total, the deductions to the
  total of deductions, and net pay = gross total + benefits − deductions. The database refuses a net pay below
  zero or that does not agree with its totals.
- **D9 — The page is saved too.** The answer of « Calcul », for the month and for each agent, is kept as it was,
  so that a saved month is read again exactly. It serves the display only: every later phase reads D6 and D7.
- **D10 — Never changed, never deleted**, as the lines of the monthly statements. Nothing of a sanction is
  saved but the dates, the rate and the amount (6.9 D20).
- **D11 — Written in bulk, with one audit entry** under `paie` for the submission: the number of agents and the
  total net pay. The rows carry their author and time, and cannot change.

### The lock of scales and items

- **D12 — A scale version is used** when its effective date is not after the last day of a month in the circuit
  or closed with figures. It can no longer be corrected: a change is a new version. After a rejection it can
  be corrected again.
- **D13 — An item is used** when a saved line of such a month holds it: its nature, mode, role and base no longer
  change, as with an entry of the month (6.21 D20). Labels, order and closing date do.
- **D14 — A new version dated in a closed month** is still accepted, as for a decision taken late. It does not move
  the saved figures; phase 6.14 pays the difference.

### The CNSS catch-up

- **D15 — Which months.** Every closed month with saved figures where the agent's CNSS was pending, and which no
  later saved month has caught up. The day the affiliation starts does not matter: the cahier says
  « puis régularisée ».
- **D16 — When.** The first month in which the agent is affiliated (6.8 D3), in one go **(asked)**, the
  assumption of `Q51`.
- **D17 — How much.** For each month, the base and the rate saved then, rounded as the CNSS was. Today's rate and
  salary play no part.
- **D18 — One line per month caught up**, « Cotisation CNSS, octobre 2026 », with the item of the CNSS. It enters
  the total of deductions. The IPR, the union dues and the limit of a deduction by decision do not change.
- **D19 — Never below zero, never stuck.** The oldest months first, as long as the whole month fits in the net
  pay. The others wait for the next pay, and « Calcul » says how many and how much. Deductions that exceed the
  pay without the catch-up still make the agent « À compléter » (6.21 D23).
- **D20 — The employer share does not change**: it was computed for the pending months too (6.8 D11).

### The pages and access

- **D21 — « Calcul » says what it shows**: « Simulation » for a live month, « Chiffres enregistrés » with the day
  and the state of the closing for a saved one. The list of months offers the closed ones. A month closed
  before this phase is offered too, and says it has no figures.
- **D22 — « Soumettre la clôture » shows the month first**: the number of agents, the gross total, the
  deductions and the net pay. With agents « À compléter », it gives their number, a link to « Calcul », and no
  button to submit.
- **D23 — « Périodes » shows the same four figures** for a month with saved figures, with a link to « Calcul ».
- **D24 — « Validations » still shows no amount** (6.3 D13): its link to « Périodes » leads to them.
- **D25 — Who.** Nothing new: whoever reads « Calcul » reads the saved months, whoever submits the closing
  saves them.
- **D26 — The number of queries stays fixed**, live, saving and reading.

## To confirm with the ARPTC

- **`Q51`**, still open: is the missed CNSS recovered in one month or in several, and is there a limit to what is
  taken from one pay? Does the ARPTC owe its own share for these months?

## Risks

- **A long submission.** It computes and saves every agent in one request, where the server allows 120 seconds.
  The volume check with 500 agents measures it.
- **One incomplete file stops the pay of everyone** (D2). « Calcul » lists these agents all month long.
- **A large catch-up can leave almost nothing to pay** (D19) after a long pending affiliation. « Calcul » shows
  it before the submission, and `Q51` can spread it.
- **The months closed before this phase** give no catch-up. Rémunération can withhold them with an item « Montant
  saisi » of nature « Retenue ».

## Findings

Noted while building, 2026-12-16:

- **With 500 agents**, on the development machine: « Calcul » live in 3.0 s, the submission in 1.7 s, a saved
  month in less than 0.1 s. The 500 net pays add up to the total shown.
- **The lock on the scales goes by date** (D12): a version replaced before the first month paid is locked too.
  The message says so, rather than « used by the month ».
- **A failed submission saves nothing**: the lines of each payslip are added up again before they are saved,
  and one that does not agree with its totals stops the submission.
- **The demo agent « À compléter »** is a new hire without a grade (Mulongo). Kanku, who was the missing case,
  moved to the grid of 2025: otherwise the past months could not close.
- **`create_demo_periodes` loads the scales and the agents of `create_demo_calcul` itself**, so it runs in any
  order. On a database that already had its closed months, they stay without figures.
- **The migrations** left the net pay of every agent of the scratch database unchanged.
