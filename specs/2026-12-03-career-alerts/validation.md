# Career alerts — validation

How to know phase 4.2 is done and `feature/career-alerts` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the walkthrough and the
documentation.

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

## 2. Common checks, for each of the five kinds **(asked)**

Each covered by an automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| C1 | **Opens at each lead time**: a deadline beyond the largest lead time opens nothing; inside it, each lead time reached opens its row; a deadline on the run day itself is open. | D1 |
| C2 | **Resolves when it goes away**: the kind's own event (D6 to D10) and a corrected date resolve the open rows; a moved date opens new ones; a pending entry changes nothing. | D2, D6–D10 |
| C3 | **Fixed query count**: a run's query count is the same with 10 and with 200 agents (500 for the cost note). | D5 |
| C4 | **Exited agents left out**: an agent with a validated exit before the deadline gets no alert; their open ones resolve. | D3 |

## 3. Acceptance criteria per kind

| # | Criterion | Decision |
| --- | --- | --- |
| T1 | The migrations create the five types, active, with their default lead times; after `migrate` each has Gestion de carrière, its chef de service and the Direction RH, with an audit entry. | D1, D4 |
| K1 | A validated CDD ending in 60 days opens the 90-day alert on the `Contrat`; a validated contract starting the next day resolves it; a CDI raises nothing. | D7 |
| K2 | A probation ending in 20 days opens the 30-day alert, and the 15-day one once 15 days are left; correcting `fin_periode_essai` moves them. | D6 |
| K3 | A suspension's planned end opens its alerts; a validated renewal moves them to the new period's end; a validated reprise resolves them. | D9 |
| K4 | A validated interim ending in 20 days opens its alerts for the agent assuring it. | D10 |
| K5 | An agent reaching 65 in 200 days opens the 365-day alert on the `Agent`; the career date wins when earlier; a suspension not counted moves the date; an overdue one is past due. | D8 |
| K6 | Without `AGE_RETRAITE` or `DUREE_CARRIERE` the retirement kind yields nothing and the run records a French warning. | D8 |
| L1 | Each kind's object label reads as in D11 on `/api/alertes/`. | D11 |

## 4. Walkthrough on the scratch servers **(asked)**

On the scratch database with the demo data, backend, frontend and worker running:

1. Run the engine; sign in as Gestion de carrière: the « Alertes » page lists one alert per
   kind, each with its label, due date and lead time; the type filter offers the five types.
2. Record and validate a renewal of the demo CDD, run again: its alert is resolved (state filter
   « Fermées »).
3. Record and validate the reprise of the demo suspension, run again: resolved.
4. Change a career type's lead times in Référentiels, run again: the new lead times apply.
5. A user outside the recipient groups (Rémunération) does not see the career alerts.
6. Dark theme and phone width.

## 5. Documentation **(asked)**

- `docs/user-guide.md`: the alert types list in the « Alertes » section, screenshots retaken;
  `user-guide.html` rebuilt.
- `specs/roadmap.md`: 4.2 ticked.
- `specs/tech-stack.md`: only if something changed.
- `CHANGELOG.md`: through the changelog skill.
- Findings recorded in `requirements.md`.
