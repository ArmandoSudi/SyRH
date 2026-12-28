# Dashboard — requirements

Roadmap phase **9.3 Dashboard**: the home page shows the real figures of the ARPTC's staff.

Branch: `feature/dashboard`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `TRA-08` (« afficher effectif, répartition par sexe, âge, grade et service, masse salariale,
  absentéisme, dépenses médicales, départs prévus »).
- **Already in place**: a home page with demonstration figures and the card « Mes alertes »; every figure is computed
  somewhere: the columns of the lists (9.2), the retirement forecast (3.8), the attendance report (4.8), the closings of the pay
  (6.10), the medical consumption (7.8).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — Four blocks, each with the rights of its module** **(recommended)**: the staff for who opens Agents, the absenteeism
  for Présences, the payroll mass for who reads the calculation of the pay, the medical spend for Social. A block one may not
  open is not on the page, nor asked from the server.
- **D2 — Headcount**: the agents « En activité » today, as in the list of agents. Those detached or on leave of absence are
  said beside it. The hires and exits of the year, and the headcount at the end of the last twelve months.
- **D3 — Splits**: sex, age (under 30, 30 to 39, 40 to 49, 50 to 59, 60 and over), category, grade, service.
- **D4 — Planned departures**: the next twelve months, late ones included: retirement forecast, end of a contract, exit already
  decided. One row per agent, the earliest.
- **D5 — Payroll mass** **(recommended)**: what the pay costs the ARPTC: gross, legal benefits and employer's contributions, for the
  closed months only.
- **D6 — Absenteeism**: the rate of the attendance report, for the last twelve months; the current one to date.
- **D7 — Medical spend**: the validated invoices of the last twelve months, in each currency, never added together.
- **D8 — Nothing is stored**: the figures are those of the moment. One block that fails does not stop the others.

Out of scope: choosing one's blocks; a dashboard by service.

## Open points

`Q81`, a new question: does the Direction générale need a profile of its own to read it, and is the payroll mass the one it follows?
The merge does not wait for it.
