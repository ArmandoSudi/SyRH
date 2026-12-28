# Results and certificates — requirements

Roadmap phase **8.3 Results and certificates**: who attended a session, with what result, the certificate obtained, and all
of it in the agent's record.

Branch: `feature/training-results`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-05` (« la présence, le résultat et le certificat ou diplôme obtenu, avec la pièce
  numérisée »), `FOR-07` (« alimenter le dossier de l'agent avec les formations suivies et les compétences acquises,
  consultables par la Gestion de carrière »).
- **Already in place**: sessions and enrolments (8.2), the agent's encrypted documents (2.6), the documents each kind of event
  asks for (« Formation » is one of them).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: attendance, result, certificate, the card « Formations » of the agent's record.

Out of scope: the evaluation of the training by the agent and their superior (`FOR-08`): no roadmap phase has it, see `Q76`;
the effect on absences (8.4); the certificate SyRH itself would print (9.1).

## Decisions

- **D1 — Once the session is over**, for its validated enrolments only.
- **D2 — Attendance**: « Présent », « Présent en partie » with the hours followed, « Absent ». The first counts the session's
  hours, the last none.
- **D3 — Result**: « Réussite », « Échec » or « Sans évaluation ». None for an absent agent.
- **D4 — Entered for the whole session at once**, all or none, and corrected in the same place. **No second validation**
  **(recommended)**: the chef validated the enrolment, and these are the organisation's facts. The audit log keeps each change.
- **D5 — The certificate** is a scanned file, with its title, in the agent's documents, under a type that « Formation » asks
  for in the Référentiels. A new file replaces the old one, which is retired, never deleted. An absent agent has none.
- **D6 — A session with results** can no longer be cancelled or moved to the future, nor its agents withdrawn. Its length
  cannot drop below the hours an agent followed.
- **D7 — The agent's record** shows a card « Formations »: every validated training, to come or over, with its result and its
  certificate, and the skills acquired. Whoever opens the record reads it.
- **D8 — A skill is acquired** when the agent attended, even in part, and did not fail.

## Open points

`Q76`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Is the evaluation of trainings (`FOR-08`) wanted, on what form? | Not built |
