# Seniority bonus — requirements

Roadmap phase **6.5 Seniority bonus**: each month, an agent receives the amount of their grade for
each completed year of seniority. It joins the calculation of
[6.4 Base salary](../2026-12-15-base-salary/requirements.md) and its « Paie › Calcul » tab.

Branch: `feature/seniority-bonus`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-10`: the annual bonus (prime d'annuité) is the payslip's seniority bonus; it grows on each
    anniversary, by a scale per grade.
  - `REM-26`: it comes from the years of seniority and the scale per grade. It enters the gross
    total, not the base of the IPR.
  - Section 7.6: on the payslip, the gross total is the sum of the gains, the seniority bonus
    included. Transport and housing are apart, under « Avantages légaux ».
- **Questions**: `Q6` (answered): one bonus, with a scale per grade.
- **Fixed rule** (`missions.md`): an unjustified absence deducts base salary and transport only.
- **Already in place**:
  - `agents.durees.anciennete_au()`: completed years on a day, without the suspensions that do not
    count (3.5). Milestone 6 reads them on the first day of the pay period (3.5 D7);
  - the pay item ANC, a gain with the role « Prime d'ancienneté » (6.1 D9), whose scale is an amount
    **per year of seniority** for each grade (6.2 D4);
  - `paie.prestation.calculer()`: the days due, and the month split into periods (6.4 D3, D4).

## Scope

### In scope **(asked)**

1. **The calculation** of the bonus, in the 6.4 engine, with the gross total so far.
2. **The API and « Paie › Calcul »**: the bonus, the gross total, and in an agent's detail the years
   and the amount per year.
3. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| The bonus on the agent summary page | Not built **(asked)** |
| The other gains of the gross total: family allowances, school bonus, overtime, interims | Phases 6.7 and 6.9 |
| Deductions and net pay | Phase 6.8 |
| Storing the results | Phase 6.10 |
| A seniority corrected after the month is closed | Phase 6.14 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### The bonus

- **D1 — Every month (asked).** The bonus is a line of each month's pay, not a yearly payment. The
  « annuité » is the anniversary that adds a year to it.
- **D2 — The years on the 1st (asked).** The completed years on the first day of the month, from
  `anciennete_au()`, for the whole month. An anniversary on the 1st counts in that month; on any
  later day, from the next month. An agent hired after the 1st has none.
- **D3 — The amount (asked).** For each period of the month: amount per year of the grade × years / 26
  × days due. It follows the days due and the split of 6.4 (D3, D4), so a hire, an exit, a
  suspension or a change of grade in the month applies to it as to the base salary. A full month
  gives exactly amount × years.
- **D4 — One split.** A new version of the seniority scale in the month also cuts it. It does not for
  an agent without a completed year, who gets nothing from it.
- **D5 — Rounding.** As 6.4 D7: decimal numbers, multiplied before divided, each amount of a period
  rounded once, to the cent, half up.
- **D6 — Absence does not reduce it (asked).** Unjustified absence, sickness and maternity leave the
  bonus whole. The deduction stays (base salary + transport) / 26 × days.

### What the screen shows

- **D7 — Gross total.** Base salary + seniority bonus, before any deduction, as on the payslip:
  transport is a statutory benefit and stays out of it. The prestation keeps its fixed definition,
  base salary + transport − deduction, without the bonus. The page says that the gross total does
  not hold the other gains yet.
- **D8 — Never a silent zero.** An agent with at least one completed year needs an open seniority
  item and an amount for their grade. Without them the whole agent is « À compléter », with the
  reason, as in 6.4 D9. Below one year the bonus is 0.00 and nothing is asked of the scale.
- **D9 — In the list**: the bonus and the gross total as columns and in the totals. **In the
  detail**: the years on the 1st, then in each period a « Prime d'ancienneté » line whose monthly
  amount shows how it is reached (« 6,50 × 8 ans »); the line is left out without a completed year.
- **D10 — Same access, still not stored**: `paie.view_calcul`, read only, refused for a closed month
  (6.4 D13, D14). The number of queries stays fixed whatever the number of agents.

## To confirm with the ARPTC

One question, `Q47`, that does not block the phase:

- is an agent absent without justification all month still paid the bonus (D6)?
- does the time in détachement, which counts toward seniority, raise the bonus on return (open point
  of 3.5)? SyRH says yes to both.

## Findings

- **No migration**: the item ANC, its role and its scale were in place since 6.1 and 6.2.
- **The seniority scale is now needed.** Until Rémunération enters it, every agent with a completed
  year is « À compléter », their base salary included (D8).
- **One prefetch for seniority.** `durees.avec_anciennete()` loads what `anciennete_au()` reads, for
  the pay and for the annual leave, which had its own copy.
- **A cut can move a cent.** Each part of a month is rounded (D5), so a new seniority scale in the
  middle of a month can move that month's base salary by one cent, as a new transport scale already
  could (6.4 D7).
- **Eleven columns** overflowed a 1280-pixel screen by 146 pixels; tighter cells hold them all.
- **Demo agents.** `create_demo_calcul` adds a fourth one, whose anniversary falls on the 20th of the
  current month; the hire, the exit and the promotion of 6.4 cover the other cases.
