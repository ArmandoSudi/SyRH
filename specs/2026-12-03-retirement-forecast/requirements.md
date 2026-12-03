# Retirement forecast — requirements

Roadmap phase **3.7 Retirement forecast**: list the agents who will reach the retirement age (65)
or the career length (30 years), by year, and mark those due within 12, 6 and 3 months (`CAR-14`,
`CAR-15`). Seventh phase of Milestone 3 (Gestion de carrière). It computes; it records nothing.

Branch: `feature/retirement-forecast`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - section 2: retirement comes as soon as the first of two conditions is met, 30 years of career
    counted from the hiring date at the ARPTC, or 65 years of age;
  - `CAR-14`: flag 12, 6 and 3 months ahead the agents reaching 30 years of career or 65 years of
    age;
  - `CAR-15`: produce the forecast list of retirements by year;
  - `TRA-04` (alerts and notifications) comes in Milestone 4.
- **`docs/questions-ouvertes.md`**:
  - `Q3` (answered): a disponibilité does not count toward the 30 years, a détachement does;
  - the 65 and 30 values are the working hypothesis, kept as general parameters.
- **`missions.md`**: principle 6 (rules are parameters), anticipate career deadlines (mission 5).
- **Already in place**:
  - general parameters (1.7): `Cle.AGE_RETRAITE` (65) and `Cle.DUREE_CARRIERE` (30), read with
    `Parametre.valeur_au(cle, jour)`;
  - 3.5: `durees.carriere_au(agent, jour)`, the career net of the suspensions that do not count,
    with its reference date and `suspendue`;
  - 3.6: `Sortie`, `Agent.sortie_au(jour)`, `AgentQuerySet.sortis(jour)`; reasons RET-ANC and
    RET-AGE flagged `retraite`;
  - `Agent.date_naissance` is required;
  - the « Carrière » menu entry is a placeholder (`accounts.access_carriere`);
  - `openpyxl` in the stack (data import, 2.15).
- **Next phases**: 4.2 career alerts read the same computation for the 12/6/3-month alerts;
  6.16 final settlement.

## Scope

### In scope

1. **The forecast date of each agent in service**: the earliest of the age date and the career
   date, its reason, and the marks (due within 3, 6 or 12 months, overdue, career suspended,
   incomplete data).
2. **The forecast page**, grouped by year, horizon chosen by the user.
3. **The line on the agent's fiche**: forecast date and reason.
4. **The Excel export** of the page.
5. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Scheduled alerts and notifications at 12, 6 and 3 months | Phases 4.1, 4.2, 4.4 |
| Recording the retirement itself | Done in 3.6 (Sortie) |
| Final settlement | Milestone 6 (6.16) |
| A PDF of the forecast | Not built **(asked)** |
| Forecasts under parameter values scheduled for later | Not built: today's values (D4) **(asked)** |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-03.

### The date

- **D1 — The last day in service.** **(asked)** The forecast date is the day before the
  anniversary: the day before the 65th birthday (age date) or the day before the career reaches
  30 years (career date). It matches the exit's `date_sortie`, the last day included (3.6 D2).
- **D2 — The earliest of the two.** The forecast date is the earlier of the age date and the
  career date; its reason is « Limite d'âge » or « 30 ans de carrière ». When both fall on the
  same day, the age wins (it needs no career measure).
- **D3 — The career date.** The career reaches 30 years on the anniversary of the reference date
  from `carriere_au` (hiring date moved forward by the days that do not count, 3.5 D4), so a
  disponibilité already ended pushes it later. An agent born or hired on 29 February reaches the
  anniversary on 1 March in a common year, the rule `durees.py` already applies to age and
  seniority, so the last day is 28 February (see Findings).
- **D4 — Today's parameter values.** **(asked)** `AGE_RETRAITE` and `DUREE_CARRIERE` are read as
  they stand today; a value dated later is ignored until it applies. A missing parameter shows a
  French error on the page, not an empty list.
- **D5 — A stopped career.** **(asked)** While the career is suspended today (a disponibilité in
  progress, or past its end without reprise: `suspendue`), the career date cannot be known: the agent is forecast by
  the age date only, marked « Carrière suspendue ».
- **D6 — Incomplete data.** **(asked)** An agent without a validated contract, or whose last
  contract has ended, has no career to project: forecast by the age date only, marked « Données
  incomplètes ». An agent hired on a later day is projected from that day. (The birth date is
  always present.)

### Who is listed

- **D7 — Agents in service.** Every agent not out of service today (no validated exit whose last
  day is before today, 3.6 D8), whatever their status (suspended agents included). A pending exit does not remove the agent; an agent
  with a validated exit in the future is still listed, with the exit's date shown alongside.
- **D8 — Overdue.** **(asked)** An agent whose forecast date has passed without a validated exit
  is « En retard » and shows first, before the years.
- **D9 — The marks.** **(asked)** « Dans 3 mois », « Dans 6 mois » or « Dans 12 mois » when the
  forecast date falls on or before the same day that many months from today (the smallest that applies). They are
  computed on display; alerts stay in 4.2.

### The page

- **D10 — A page beside the agents.** **(asked)** A « Prévisions de retraite » page at
  `/agents/retraites`, with its own « Retraites » menu entry like « Pièces des agents » (see
  Findings: the « Carrière » module does not open for every agent reader): overdue agents first, then one group per year with its count;
  each row shows the agent (link to the fiche), unit and function today, birth date, hiring date,
  forecast date, reason and marks.
- **D11 — The horizon.** **(asked)** The user chooses 1 to 15 years, from the current year;
  5 by default. A filter by unit (with its sub-units) and by reason.
- **D12 — The fiche line.** **(asked)** The agent summary shows « Retraite prévue le … (reason) »
  with its mark, and nothing once the agent has exited.
- **D13 — Excel export.** **(asked)** An `.xlsx` with the same filters, one row per agent in the
  page's order, the year as a column, a title row with today's date and the parameter values.

### Access

- **D14 — Readers.** **(asked)** Every profile that reads agent records (all RH profiles and
  Auditeur) reads the forecast and the export, under the Agents module's permission; the
  « Retraites » menu entry shows for them; anonymous gets `401`, a profile without Agents
  (Administrateur système) `403`. Nothing is written, so nothing is audited.

### The computation

- **D15 — One function.** `durees.retraite_prevue(agent, jour) -> Retraite | None` returns the
  forecast date, reason, age date, career date and marks; the page, the export, the fiche and
  phase 4.2 read it. The list prefetches contracts, suspensions and exits so the query count does
  not grow with the number of agents.

## Findings

- **29 February** (D3, 2026-12-03): the spec question said 28 February for the anniversary;
  `durees.py` already reaches it on 1 March in a common year, for age and seniority. The forecast
  keeps that one rule, so the last day in service is 28 February: the agent is never shown 65
  years old while still forecast in service.
- **Access** (D10, D14, 2026-12-03): the « Carrière » module opens only for Gestion de carrière,
  its chef, the Direction RH and the Auditeur. Opening it to every agent reader would change the
  roles matrix, so the page sits beside the agents, under the Agents permission, and the
  « Carrière » placeholder stays.
- **No career departure in the demo** (2026-12-03): the demo contract types open in 2015, so no
  demo career reaches 30 years before 2045. The demo shows age departures (Ilunga within 3
  months, Lokwa within 12, Uwimana overdue); the career reason is covered by the tests. Uwimana's
  hiring is still in validation, so she also shows « Données incomplètes ».
- **`Agent.sortie_au` reads a selected exit** (2026-12-03): with `select_related("sortie__operation")`
  it needs no query; the agent detail and the forecast use it.
- **Empty years are listed** with « Aucun départ prévu », so the horizon reads at a glance; with
  real data most years will have departures.
- **Walkthrough** (2026-12-03, scratch servers): the page as `demo.carriere` in light and dark
  themes and at phone width, the export rows checked against the screen (read through the API
  on the scratch database), Ilunga's fiche line. The horizon change and the filters were checked
  through the API and the Vitest tests rather than by clicking. The Auditeur's access is
  covered by the API tests, not clicked through.
