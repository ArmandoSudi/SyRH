# Base salary and prestation — requirements

Roadmap phase **6.4 Base salary and prestation**: for a month and each agent, the days due on the
26-day base, the base salary, the transport and the deduction for unjustified absence. It is the
first phase that computes pay.

Branch: `feature/base-salary`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-24`: each component depends on the agent's grade; a change of grade applies the new amount
    from its effective date.
  - `REM-25`: the base salary is days times a daily rate, on a configurable monthly base (26).
- **Fixed rules** (`missions.md`, 2026-12-14): the pay (prestation) is base salary + transport;
  x days of unjustified absence deduct (base salary + transport) / 26 × x.
- **Already in place**:
  - `paie.baremes.valeur_au()`, the amount of a grade on a day (6.2 D8);
  - `agents.jours_paie`, the days of absence that change pay, Monday to Saturday without public
    holidays, and a full month that counts 26 (5.5 D3 to D6);
  - the parameter `jours_base_paie` (5.5 D6); the pay items SAL-BASE, TRA and ABS (6.1 D9); the
    months of pay (6.3).

## Scope

### In scope **(asked)**

1. **The calculation**: the days due, the base salary, the transport and the absence deduction of
   each agent for a month, split by days when the agent's service or grade changes in the month.
2. **The API and the roles.**
3. **A « Paie › Calcul » tab**, computed live; nothing is stored.
4. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Storing the results, simulation, the run for every agent | Phase 6.10 |
| Transport withheld during sickness and maternity; housing | Phase 6.6 |
| « Retenue sur salaire » absences (no type uses that effect today) | Phase 6.6, once `Q8` is answered |
| Days from the validated monthly statement, and its late corrections | Phase 6.9; until then, the validated absences are read directly |
| Deductions decided by a sanction | Phase 6.9 |
| CNSS, IPR, union dues, net pay | Phase 6.8 |
| Corrections of months already closed | Phase 6.14 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### The days

- **D1 — In service.** A day is in service when the agent has a validated contract in force, is not
  suspended (disponibilité, détachement) and has not left. An agent with at least one counted day
  in service in the month is in the calculation. Interns and day labourers have their own
  registers and are not.
- **D2 — Counted days (asked).** Monday to Saturday without public holidays, as for absences
  (5.5 D3).
- **D3 — Days due (asked).** A full month in service is 26 days, whatever its number of counted
  days. Otherwise each counted day out of service removes one, and at least one day stays due:
  26 − min(days out of service, 25). 26 is `jours_base_paie` on the first day of the month.
- **D4 — Split by periods (asked).** The month is cut where the grade changes, and where a new
  version of one of the two scales takes effect. Each period gets its counted days in service; the
  difference with the days due goes to the longest one, the latest on a tie. Neighbouring periods
  with the same amounts are one.
- **D5 — Days of absence.** The validated absences whose type is « Non rémunérée », on counted days
  in service. The count follows 5.5 D4 and D5, the other effects included, but within the agent's
  own days: absent on every counted day in service, they lose all the days due; otherwise at most
  the days due minus one. For an agent in service all month the figures are those of the monthly
  statement. Each day takes the rate of its period; the difference, if any, goes to the period
  with the most days of absence, never beyond its days due.

### The amounts

- **D6 — Formulas.** For each period, with the amounts of its grade:
  - base salary = monthly amount / 26 × days due;
  - transport = monthly amount / 26 × days due;
  - deduction = (base salary + transport) / 26 × days of absence.
- **D7 — Rounding.** Decimal numbers only, never floats. The daily rate is not rounded; each amount
  of a period is rounded once, to the cent, half up. A full month gives exactly the scale's amount.
  An agent absent on all the days due has a deduction equal to what is due, so nothing is left over.
- **D8 — The deduction is its own line.** The base salary is shown for the days due, and the
  deduction apart, on the item « Retenue pour absence » (6.1 D9). Prestation = base salary +
  transport − deduction.
- **D9 — Never a silent zero.** Without a grade on a day in service, without an amount for the grade,
  or without an open item, the agent has no amounts but a reason in French: « Aucun classement au
  … », « Pas de salaire de base pour le grade … ». A scale amount of zero is a value, not a gap.
- **D10 — A role for transport.** The engine finds its items by role, never by code (6.1 D5), and
  transport has none. A new role « Transport », with an amount per grade, and a data migration that
  moves TRA from « Barème par grade » to « Calculé par SyRH » with that role. Its scales are kept.
  If Rémunération has changed the item, the migration leaves it and the tab says which item is
  missing (D9).

### The page and access

- **D11 — « Paie › Calcul »**, after « Périodes ». It shows one month among those « Ouverte » or
  « En cours », the month in progress first: a row per agent with the matricule, name, grade, days
  due, days of absence, base salary, transport, deduction and prestation; the totals; a search and
  a filter on the agents with a problem, whose number is always visible. Opening an agent shows the
  periods, the daily rates, the absences and what makes the month incomplete.
- **D12 — Said on the page.** « Calcul du jour, non enregistré »: the figures follow the records
  until 6.10 stores them. Days of sickness and maternity are shown with a note that transport is
  still counted in full, until 6.6.
- **D13 — Closed months show no figures.** Nothing was stored for them, and figures that move would
  contradict a closed month (6.3 D8). The API refuses them with a message.
- **D14 — Who.** A new right, `paie.view_calcul`, for Rémunération, its chef and the Direction RH,
  who already read the scales. The others get `403`, the Administrateur système and the Auditeur
  included. The page only reads: nobody writes here.
- **D15 — A fixed number of queries**, whatever the number of agents.

## To confirm with the ARPTC

None of these blocks the phase; each is one rule in one place.

- **Days due for a partial month (D3, `Q44`).** Days out of service are deducted, as absences are. In a
  month of 24 counted days, an agent who serves 12 is due 14, not 12.
- **The base of CNSS, IPR and union dues** (`Q45`) when days are deducted: the base salary before or after
  the absence deduction? To settle for 6.8.
- **A mise à pied** (`Q46`): is it unpaid? Today it changes no status (sanctions D10) and no pay. To settle
  for 6.9.
- **`Q8`**: the extent of the deduction during sick leave. To settle for 6.6.

## Findings

- **The days in service already existed** in the attendance report (5.7). They moved to
  `agents/service.py`, so the two pages cannot disagree.
- **Agents on a closed grade.** A demo agent still holds the AT2 of the 2015 grid, closed in 2025,
  so the scales have no amount for that grade and the agent is « À compléter ». Real agents may be
  in the same case after a change of grid: the filter lists them.
- **The monthly statement and a partial month.** For an agent in service only part of the month
  and absent on all of it, the statement counts the days of the whole month (5.5 D4) while the pay
  counts the agent's own days due (D5). Phase 6.9 must keep the second when it reads the
  statements.
- **Multiplied before divided.** 780 / 26 × 26 is exact in any order, but 100 / 26 × 26 is not:
  the monthly amount is multiplied by the days first, then divided by 26, and rounded once.
- **Demo agents.** `create_demo_calcul` adds three: a hire, an exit, and a promotion with two days
  of unjustified absence.
