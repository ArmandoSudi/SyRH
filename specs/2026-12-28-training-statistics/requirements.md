# Training statistics — requirements

Roadmap phase **8.6 Training statistics**: who was trained in a year, for how many hours, at what cost. It closes milestone 8.

Branch: `feature/training-statistics`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-10` (« produire les statistiques : agents formés, heures de formation, coût par service, par
  sexe et par catégorie »).
- **Already in place**: sessions and costs (8.2), attendance and hours (8.3), the plan (8.5), the headcount by day (attendance
  report), the Excel files of the medical consumption (7.8).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — A year, its sessions that are over** **(recommended)**: those whose first day is in the year, cancelled ones left out,
  with their validated enrolments. The budget reads the same year.
- **D2 — Trained** is an agent who attended, fully or in part. Absent, or attendance not entered yet: not trained. The page
  says how many attendances are missing.
- **D3 — Hours**: those followed, as entered.
- **D4 — Cost**: the cost of a session in USD, shared equally between its validated enrolments, absent ones included: their
  place was paid. A session without a cost, or without anyone, is said apart.
- **D5 — Four readings**: by service, sex, category, training. The unit and the category are those of the session's first day.
  A bureau counts in its service; a unit above a service counts as itself.
- **D6 — Share trained** **(recommended)**: the agents in service at the end of the year, or today, who were trained, out of all
  of them in the group. It shows who is left out. Not by training.
- **D7 — Excel**: one sheet per reading, and one with every enrolment. For whoever opens Formation.
- **D8 — An agent trained twice counts once** in « agents formés », twice in the enrolments.

Out of scope: charts, which come with the dashboard (9.3); the comparison between years.
