# Sessions and participants — requirements

Roadmap phase **8.2 Sessions and participants**: each time a training is given, where, when, by whom, at what cost, and the
agents who attend it.

Branch: `feature/training-sessions`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-04` (« intitulé, organisme, lieu (local ou à l'étranger), dates, durée, coût, participants »).
- **Circuits** (questions-ouvertes, section 6): « Inscription à une formation »: entered by Formation, validated by its chef,
  no approval by the Direction RH when it is in the approved plan.
- **Already in place**: the catalogue (8.1), the circuit (2.11), who is in service on a day.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: sessions, enrolments and their validation, cancellation of a session, withdrawal of an agent.

Out of scope: attendance, results and certificates (8.3); the effect on absences (8.4); the plan, and the approval of what is
outside it (8.5); convocations (9.1).

## Decisions

### The session

- **D1 — A session** gives one training of the catalogue by one organisation: a town and a country, or « à distance », a first
  and a last day, a length in hours, a cost, and if needed a number of places.
- **D2 — At home or abroad** is read from the country. The place and the length are proposed from the organisation and the
  training.
- **D3 — The cost** is the whole session's, travel included, in USD or in CDF. In CDF the rate of the day is required, so that
  the budget (8.5) can add up. It may be left empty until known.
- **D4 — Its state is worked out from its dates**: prévue, en cours, terminée; or annulée. A past session may be entered: the
  history matters.
- **D5 — A session is corrected in place**, unless cancelled. New dates are refused if an agent enrolled cannot follow them.
  **Cancelling** asks for a reason and cannot be undone.

### The participants

- **D6 — An enrolment is one operation per agent** **(recommended)**: each agent keeps their own decision. Formation enrols
  several agents at once, all or none, and the chef validates them all at once from the session.
- **D7 — Who**: an agent in service on the first and the last day, not already enrolled in another session on the same days,
  within the places. A refusal names the agent.
- **D8 — A rejected enrolment stays**, with its reason; the agent may be enrolled again.
- **D9 — An agent is withdrawn** with a reason once validated: the row stays, the place is free. One still waiting is rejected
  by the chef instead.
- **D10 — No approval by the Direction RH for now**: the plan does not exist yet (8.5).

## Open points

`Q75`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Does the cost of a session include travel and allowances, and who signs the enrolment? | One total; the chef validates |
