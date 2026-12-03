# Sanctions and distinctions — validation

How to know phase 3.8 is done and `feature/sanctions-distinctions` can be merged. All parts must
pass: quality gates, automated tests for every acceptance criterion, the access checks and the
browser walkthrough. **(asked)**

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |

## 2. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| T1 | Sanction and distinction types are dated, never deleted, edited by their editors; a used type's flags cannot change. | D1, D2, D6 |
| R1 | A sanction and a distinction are saved with their type, date, reason and decision, audited, never deleted. | D4, D5, D8 |
| R2 | Deduction, dates and amount are required by the type and refused otherwise; bounds and end ≥ start enforced. | D4 to D6 |
| R3 | A closed type, a day outside any contract, a day after the exit, a decision in the future or after the date of effect are refused. | D7 |
| R4 | Submission needs the type's piece. | D9 |
| R5 | A mise à pied leaves the status, circuit and benefits unchanged. | D10 |
| R6 | `retenue_au` and the amount count validated entries only. | D11 |
| E1 | A sanction is validated by the superior then approved by the Direction RH; a distinction stops at the superior; the author cannot validate. | D12, D13 |
| E2 | The timeline shows both events with their details. | D15 |
| S1 | The Carrière card lists both by permission and state; the dialogs show the type's fields and the server's messages. | D15 |

## 3. Access checks

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects; every other profile gets `403` on writes. |
| P2 | Carrière readers, Direction RH and the Auditeur read sanctions; other agent readers get none in the list, the timeline or the event pieces, and read the distinctions. **(asked)** |
| P3 | Anonymous gets `401`. |
| P4 | Every create, correction and decision is in the audit log with its author. |

## 4. Browser walkthrough **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`).
Light and dark themes, a screenshot per step:

1. **Demo entries** **(asked)**: as `demo.carriere`, an agent's Carrière card shows the validated
   blâme, the retenue sur traitement waiting for approval and a validated distinction.
2. **A sanction end to end**: record a mise à pied with its dates and deduction, attach the
   decision and submit; `demo.chef-bureau-carriere` validates, `demo.direction` approves.
3. **A distinction**: record a prime exceptionnelle with its amount; it is validated by the chef
   without approval.
4. **Reader check** **(asked)**: as `demo.social`, the same agent shows the distinction but no
   sanction, in the card and in the timeline.
5. **Référentiels**: the « Sanctions et distinctions » tab lists the types; phone width.

## 5. Documentation

- User guide sections with screenshots; `user-guide.html` rebuilt.
- Roadmap 3.8 ticked; tech stack and changelog updated; findings in `requirements.md`.
