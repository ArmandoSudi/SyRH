# Training plan and budget — requirements

Roadmap phase **8.5 Training plan and budget**: what the services need, the yearly plan with its budget, and what is spent
against it.

Branch: `feature/training-plan`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-01` (« recueillir les besoins de formation exprimés par les services »), `FOR-02` (« établir
  le plan annuel de formation avec son budget prévisionnel »), `FOR-09` (« suivre le budget consommé par rapport au budget
  prévu »).
- **Circuits** (questions-ouvertes, section 6): « Plan de formation »: entered by Formation, validated by its chef, approved by
  the Direction RH once a year. « Inscription à une formation »: no approval « si elle figure au plan approuvé ».
- **Already in place**: the catalogue (8.1), sessions with their cost in USD (8.2), the circuit and its approvals (2.11).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: needs, plans and their versions, the follow-up of the budget, the approval of what is outside the plan.

Out of scope: a form filled in by the services themselves; a budget per service; accounting entries.

## Decisions

### The needs

- **D1 — Formation enters the needs** **(recommended)**, for a year: the service that asks, the training, how many agents, the
  priority (« Haute » or « Normale »), why. No validation: it is a request, not a decision.
- **D2 — What becomes of a need is read from the plan**: « Au plan » when the approved plan has the training, « Au plan en
  préparation », « À étudier », or « Écarté » with a reason. A need set aside can be taken back.

### The plan

- **D3 — One plan a year**, made of lines: a training, how many agents, a forecast cost in USD, a quarter if known. A training
  is there once. The budget is the sum.
- **D4 — A new plan starts from the needs**: one line per training asked for, its agents added up, its cost to fill in.
- **D5 — Circuit**: Formation submits, the chef validates, the Direction RH approves. The rule can be changed in
  Référentiels, as the others. A rejected plan is corrected and sent again.
- **D6 — A revision is a new version** **(recommended)**: it copies the approved one, and replaces it once approved. Until
  then the approved one stays in force. An approved version never changes.
- **D7 — One version in preparation at a time** for a year.

### The budget

- **D8 — Spent and committed**: the cost of the sessions not cancelled whose first day is in the year: « Réalisé » when over,
  « Engagé » otherwise. A session without a cost is counted and shown as such.
- **D9 — Outside the plan**: the sessions of trainings that the plan does not have are listed apart, and count in the total.
- **D10 — Nothing is blocked by the budget** **(recommended)**: SyRH shows what is over.
- **D11 — An enrolment outside the approved plan needs the Direction RH**, with the reason, read when it is submitted from the
  plan of the year of the session's first day. No approved plan for that year: outside too.
- **D12 — The Direction RH may approve from the session**, as the chef validates there.

## Open points

`Q78`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Who sets the training budget, and must SyRH refuse to go over it? | The plan's lines; shown, not refused |
