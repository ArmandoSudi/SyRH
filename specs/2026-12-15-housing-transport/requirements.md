# Housing and transport — requirements

Roadmap phase **6.6 Housing and transport**: the housing amount of each agent's grade joins the
month's calculation, and the transport is no longer paid for the days of sickness and maternity. It
completes the calculation of [6.4](../2026-12-15-base-salary/requirements.md) and
[6.5](../2026-12-15-seniority-bonus/requirements.md).

Branch: `feature/housing-transport`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-27`: the transport is not paid during maternity leave; the planned deduction applies during
    sick leave.
  - `ADM-05`, `ADM-06`: maternity leave lasts three months; sick leave, one day to six months.
  - Section 7.6: housing and transport are « Avantages légaux », apart from the gross total and added
    to the net.
- **Questions**:
  - `Q7` (answered): every component depends on the grade, housing included.
  - `Q8` (partly answered): transport is withheld in full during maternity leave; sick leave also
    gives a deduction, whose extent is not known.
- **Fixed rules** (`missions.md`): prestation = base salary + transport; an unjustified absence
  deducts those two only; transport is an expense incurred by the agent, so it is not due while
  they do not come to work.
- **Already in place**:
  - the days of sickness and maternity of each agent, shown in « Calcul » and not deducted yet
    (6.4 D5, D12). The type « Maternité » has the effect « Transport non versé », « Maladie » has
    « Retenue sur salaire »;
  - the pay item LOG, a statutory benefit in the mode « Barème par grade », without a role, and its
    scale (6.1 D9, 6.2).

## Scope

### In scope **(asked)**

1. **The calculation** of the housing and of the transport withheld, with a migration that gives the
   housing item its role.
2. **The API and « Paie › Calcul »**.
3. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Other items in the mode « Barème par grade » that Rémunération may add | Phase 6.10 |
| CNSS, IPR, union dues, net pay | Phase 6.8 |
| Days from the validated monthly statement | Phase 6.9 |
| Storing the results | Phase 6.10 |
| A medical certificate that arrives after the month is closed | Phase 6.14 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### Housing

- **D1 — Amount.** For each period of the month: amount of the grade / 26 × days due, as the base
  salary (6.4 D3, D4, D6). A new housing scale in the month cuts it. A full month gives exactly the
  scale's amount.
- **D2 — Absences do not reduce it (asked).** Unjustified absence, sickness and maternity leave the
  housing whole.
- **D3 — Outside the gross total and the prestation.** It is a statutory benefit: a figure of its
  own until the net pay (6.8) adds it.
- **D4 — A role for housing.** The engine finds its items by role (6.1 D5). A new role « Logement »,
  with an amount per grade, and a data migration that moves LOG from « Barème par grade » to
  « Calculé par SyRH » with that role, as 6.4 D10 did for transport. Its scales are kept. An item
  Rémunération has changed is left as it is.
- **D5 — Never a silent zero.** Without an open housing item or an amount for the grade, the agent is
  « À compléter » with the reason (6.4 D9). An amount of zero is a value.

### Transport

- **D6 — Not paid for sickness and maternity (asked).** Each counted day of an absence whose type is
  « Transport non versé » or « Retenue sur salaire » withholds 1/26 of the month's transport. The
  base salary, the seniority bonus and the housing are kept. For sickness this is the assumption of
  `Q8`, held in one place so that the answer is a small change.
- **D7 — The days.** Those of 6.4 D5: an agent absent on every counted day in service loses the
  transport of all the days due; otherwise at most the days due minus one, all absences together.
  Each day takes the rate of its period. In a period, the days of unjustified absence and the days
  without transport never exceed the days due.
- **D8 — Formulas.** For each period:
  - transport = monthly amount / 26 × (days due − days without transport);
  - transport withheld = monthly amount / 26 × days due, less the transport above.
  Each is rounded as in 6.4 D7, and the two always add up to the transport of the days due.
- **D9 — A smaller line, not a deduction.** The transport shown is the one paid. The deduction stays
  for unjustified absence only. Prestation = base salary + transport paid − deduction.

### The page

- **D10 — In the list**: a « Logement » column and total. « Transport » shows what is paid, with the
  amount withheld below it when there is one. « Jours dus » and « Absence » become one column,
  « Jours dus »: the days due, then below them the days of unjustified absence and those of sickness or
  maternity. The table still fits a 1280-pixel screen.
- **D11 — In the detail**: a « Logement » line and, in a period with sickness or maternity, the days of
  transport paid and the amount withheld. The absences of both kinds read « transport non versé »,
  which is what SyRH applies. The note saying that transport is counted in full goes away.
- **D12 — Same access, still not stored** (6.4 D13 to D15).

## To confirm with the ARPTC

- **`Q8`**, still open: does sick leave withhold the transport only, or part of the salary too?
- **`Q48`**, new: is housing paid to every agent, even one ARPTC houses, and does an agent absent
  without justification all month keep it? SyRH says yes to both.

## Findings

- **A statement of 6.4 was wrong.** Its scope says that no type uses « Retenue sur salaire »;
  « Maladie » does since 5.2. Its figures were right: those days were counted and shown with the
  maternity ones.
- **Two kinds of days in one period.** Days of unjustified absence are placed first, as in 6.4, then
  those without transport in the days left, so that no part of a month has more days of absence than
  days due.
- **Demo data**: nothing to add. `create_demo_absences` holds a sick leave and a maternity leave over
  the current month.
- **Migration on the scratch database**: only LOG changed, its mode and role, with its two scales
  kept; a second run had nothing to apply.
