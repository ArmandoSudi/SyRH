# Family allowances and school bonus — requirements

Roadmap phase **6.7 Family allowances and school bonus**: each month, an amount for every dependent
child and for the wife; once a year, a school bonus for each child, by the grade of the agent. Both
join the calculation of [6.4](../2026-12-15-base-salary/requirements.md) to
[6.6](../2026-12-15-housing-transport/requirements.md) and its gross total.

Branch: `feature/family-allowances`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-16`, `ADM-17`: the pay receives the number of dependants who give a right to the family
    allowances; a child of 25 no longer counts; the number of children recorded has no limit.
  - `REM-32`: the school bonus is paid for each dependent child, six at most per agent, by a scale
    per grade of the parent.
  - Section 7.6: the gross total is the sum of every gain.
- **Questions**:
  - `Q34` (answered): the school bonus is paid once a year, usually in September or October, a flat
    amount per child by grade; six children at most.
  - `Q40` (open): are the family allowances paid every month, and is the number of children capped?
- **Fixed rules** (`missions.md`): 20 USD for each dependent child and 30 USD for the wife, as
  parameters; the husband of a female agent is not a dependant; nothing is paid during a mise en
  disponibilité or a détachement.
- **Already in place**:
  - `Agent.enfants_a_charge(jour)` and `conjoint_a_charge(jour)`: the validated dependants on a day,
    without those whose status has ended or who have reached the age limit (phases 2.12 to 2.14);
  - the pay items ALF and SCO, gains with their roles (6.1 D9); the scale of ALF, 20 and 30 USD since
    1 January 2015 (6.2 D9); the scale of SCO, an amount per child for each grade, to be entered by
    Rémunération;
  - the parameter `enfants_max`, kept for the school bonus (children, phase 2.13);
  - `periodes.verifier_modifiable()`, the lock of a month of pay (6.3 D9).

## Scope

### In scope **(asked)**

1. **The family allowances** in the calculation.
2. **The school bonus** and the choice of its month in « Paie › Périodes ».
3. **The API and « Paie › Calcul »**.
4. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Overtime and interims, the other gains of the gross total | Phase 6.9 |
| Deductions and net pay | Phase 6.8 |
| Storing the results | Phase 6.10 |
| A birth or marriage validated after the month is closed | Phase 6.14 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### The family

- **D1 — Counted on the 1st (asked).** The dependants are those of the first day of the month, or of
  the first counted day in service for an agent not in service on the 1st. A birth, a marriage, a
  divorce, a death or an age limit reached on that day counts; on a later day, it counts from the
  next month.
- **D2 — Who.** The children and the wife given by `enfants_a_charge()` and `conjoint_a_charge()`:
  validated entries only. The age limit is the one open on the first day of the month.

### The family allowances

- **D3 — Every month, without a cap.** The assumption of `Q40`, for every dependent child.
- **D4 — Amount (asked).** For each period of the month: (children × amount per child + amount for the
  wife) / 26 × days due. It follows the days due and the split of 6.4. A new scale in the month cuts
  it, for the agents with a dependant only. Rounded as in 6.4 D7.
- **D5 — Absences do not reduce them**: unjustified absence, sickness and maternity, as for the
  seniority bonus.

### The school bonus

- **D6 — The month is chosen (asked).** Rémunération marks a month « En cours » in « Paie ›
  Périodes ». One month per calendar year: a second one is refused, and the message names the first.
  The mark can be taken off until the closing is submitted. Then it is locked with the month (6.3
  D9).
- **D7 — Amount.** Children of D1, at most `enfants_max` (read on the first day of the month) × the
  amount per child of the grade held on the day of D1, by the scale in force that day.
- **D8 — In full.** It is a yearly amount: no split by days due, by grade or by absence. An agent with
  at least one counted day in service in that month gets it; the others do not.
- **D9 — Stored apart.** `paie.VersementScolarite`: the month of pay and its year, unique, with the
  author, audited. Taking the mark off deletes it, audited. A month of pay itself still never changes
  (6.3 D4).

### Both

- **D10 — In the gross total.** Gross total = base salary + seniority bonus + family allowances +
  school bonus. The prestation does not change. The page says that overtime and interims are still
  missing.
- **D11 — Never a silent zero.** Only an agent with a dependant needs the scale of the allowances; only
  an agent with a child, in the month of the school bonus, needs its scale and `enfants_max`. When
  one is missing, the agent is « À compléter » with the reason (6.4 D9). Without a dependant the
  amounts are 0.00.

### The page and access

- **D12 — « Paie › Calcul »**: one « Famille » column with the allowances and, in its month, the school
  bonus below; a total for each. The grade moves under the agent's name, so that the table still
  fits a 1280-pixel screen. The detail gives the number of children, the wife and the day they were
  counted, a line « Allocations familiales » in each period, and the school bonus after the periods,
  with how each is reached. No name of a dependant is shown.
- **D13 — « Paie › Périodes »**: the month of the school bonus carries a mark that everyone who reads
  the months sees. The button to set it or take it off asks for a confirmation.
- **D14 — Who.** Rémunération and its chef set the month, as they open and start one. Reading follows
  6.3 for the months and 6.4 D14 for the calculation. The number of queries stays fixed.

## To confirm with the ARPTC

- **`Q40`**, still open: every month, and without a cap?
- **`Q49`**, new: is the school bonus paid for every dependent child, even under school age? Does an
  agent hired or leaving in that month get it in full, and an agent suspended that month nothing?
  SyRH says yes to the three.

## Findings

- **The parameter `enfants_max` was described as a cap of the family allowances** in the user guide.
  It is the cap of the school bonus (`Q34`); the guide is corrected.
- **A missing age limit.** As for the agent's file, every child then counts: the pay follows
  `enfants_a_charge()` and gives no reason. The parameter cannot be deleted, only closed.
- **A new scale cuts the month of any agent with a dependant**, even when only the amount per child
  changes and the agent has a wife only: the two parts then have the same amount.
- **Demo data**: the agents had a wife and up to two children; one with seven children is added.
- **Migration on the scratch database**: one new table; the months, the items and the scales
  unchanged; a second run had nothing to apply.
