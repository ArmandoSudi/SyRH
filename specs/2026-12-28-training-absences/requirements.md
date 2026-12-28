# Training and absences — requirements

Roadmap phase **8.4 Absence link**: an agent in training is not absent without reason.

Branch: `feature/training-absences`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-06` (« Signaler à l'Administration du personnel l'absence de l'agent en formation, pour qu'elle
  ne soit pas comptée comme injustifiée »).
- **Already in place**: absences (5.2), the days of absence for pay (5.6), the attendance report (5.8), enrolments (8.2) and
  attendance at the training (8.3).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: the days of training in the attendance report and in the days for pay, the conflicts between a training and an
absence, the list of the agents in training for Administration du personnel.

Out of scope: a notification by email; mission allowances.

## Decisions

- **D1 — Nothing is entered twice** **(recommended)**: a day of training is read from the validated enrolments. No absence is
  created. A cancelled session, a withdrawn agent, or an agent marked absent at the training gives no day of training.
- **D2 — An unpaid absence never counts on a day of training**: neither in the days for pay nor in the attendance report. An
  « unpaid absence » is one whose type withholds the salary and has no nature of its own (« Absence injustifiée »), read from
  the Référentiels, not from a name. When the month is already closed, the usual correction gives the days back.
- **D3 — It cannot be entered either** on a day of training, nor annual leave: the refusal names the training. Sickness and
  the other absences can, and then win over the training in the attendance report.
- **D4 — An agent on leave is not enrolled**: a session to come refuses an agent who has an absence on its days, unpaid ones
  aside. It is checked again when the enrolment is validated. A past session accepts them: the history is what it is.
- **D5 — The attendance report** has a column « En formation »: neither present nor absent, so not in the absenteeism rate.
- **D6 — Administration du personnel sees them**: the page « Absences » lists the agents in training and those who soon will
  be. Whoever opens the page reads it.
- **D7 — Transport** is paid as usual during a training, `Q77`.
- **D8 — Correcting a session** checks its agents again only when its dates change.

## Open points

`Q77`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Is transport paid during a training, and must someone be told by email? | Paid; the list on « Absences » is enough |
