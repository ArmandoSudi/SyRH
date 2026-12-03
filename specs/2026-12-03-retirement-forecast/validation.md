# Retirement forecast — validation

How to know phase 3.7 is done and `feature/retirement-forecast` can be merged. All parts must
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
| C1 | The forecast date is the day before the earlier of the 65th birthday and the 30-year anniversary, with its reason; on a tie the age wins. **(asked)** | D1, D2 |
| C2 | Born on 29 February: 65 is reached on 1 March of a common year (the `durees.py` rule), the forecast is 28 February; the same for a hiring on 29 February. **(asked)** | D3 |
| C3 | An ended disponibilité pushes the career date later by its days; a détachement does not; a disponibilité running today gives the age date only, marked « Carrière suspendue ». **(asked)** | D3, D5 |
| C4 | Without a validated contract: the age date only, marked « Données incomplètes ». **(asked)** | D6 |
| C5 | A validated exit on or before today removes the agent; a pending or rejected one does not; a future validated exit keeps the agent with its date. **(asked)** | D7 |
| C6 | Past its date with no validated exit, the agent is « En retard » and comes first. | D8 |
| C7 | The 3, 6 and 12-month marks at their boundaries; the smallest applies. | D9 |
| C8 | Today's parameter values are used, not a later one; a missing parameter gives a French error. | D4 |
| A1 | The API groups by year within the horizon (1 to 15, default 5), filters by unit with sub-units and by reason, in a fixed number of queries. | D10, D11, D15 |
| A2 | The export has the same rows in the same order, the year column and the header with the date and parameter values. | D13 |
| A3 | The agent detail returns the forecast; none after an exit. | D12 |
| S1 | The page shows the overdue block, the year groups with counts and the tags; the fiche shows « Retraite prévue le … ». | D10, D12 |

## 3. Access checks

| # | Check |
| --- | --- |
| P1 | Every agent-reading profile (all RH profiles, Auditeur) reads the page and the export and sees the « Retraites » menu entry. |
| P2 | Anonymous gets `401`; the Administrateur système (no Agents module) gets `403`. |

## 4. Browser walkthrough **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`).
Light and dark themes, a screenshot per step:

1. **Agents due this year** **(asked)**: as `demo.carriere`, open « Retraites »: the demo agents
   reaching 65 within 3 months and 30 years within 12 months show in the current year with
   « Dans 3 mois » and « Dans 12 mois ».
2. **Overdue** **(asked)**: the overdue demo agent shows first, « En retard »; the retired agent
   (Mavungu) is absent.
3. **Horizon and filters**: change the horizon to 10 years and filter by a unit and a reason.
4. **Excel export** **(asked)**: download the file and check its rows match the screen.
5. **Fiche**: an agent's summary shows « Retraite prévue le … » with its tag.
6. **Reader**: as the Auditeur, the page opens read-only; phone width.

## 5. Documentation **(asked)**

- User guide section « Prévisions de retraite » with screenshots; `user-guide.html` rebuilt.
- Roadmap 3.7 ticked; tech stack and changelog updated; findings in `requirements.md`.
