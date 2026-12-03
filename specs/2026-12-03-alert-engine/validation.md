# Alert engine — validation

How to know phase 4.1 is done and `feature/alert-engine` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the run checks, the access checks,
the browser walkthrough and the documentation. **(asked)**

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
| T1 | `TypeAlerte` refuses empty, out-of-range or repeated lead times and a code with no calculator; its code is fixed once alerts exist; changes are audited. | D5, D6 |
| T2 | The migration creates `ENFANT_LIMITE_AGE`, active, 90 and 30 days, groups Administration du personnel and Direction RH. | D7 |
| E1 | A deadline at 60 days opens the 90-day alert only; at 20 days the 30-day alert is added; a deadline first seen at 20 days opens both. | D9, D10 |
| E2 | Past its due date an alert becomes `echue`. | D11 |
| E3 | A vanished deadline, or one of a deactivated type, becomes `resolue` with its date and run; a moved due date resolves the old rows and opens new ones; no row is ever deleted. | D11 |
| E4 | A failing calculator rolls back the run's alert writes, records `echouee` with the error, and the next run succeeds. **(asked)** | D15 |
| E5 | A run started while another holds the lock records `ignoree` and writes no alert. | D3 |
| K1 | A child of a validated parent reaching 25 in 60 days gets an alert on the `Enfant`, due on the 25th birthday; a validated end resolves it, a pending end does not; an exited parent's child gets none. | D16 |
| K2 | Without `AGE_LIMITE_ENFANT` the kind yields nothing and the run records a French warning. | D16 |
| A1 | `/api/alertes/` returns only the alerts of the user's groups' types, open ones soonest first, with the state filter and the 90-day window for closed ones. | D17, D18 |
| A2 | `/api/alertes/derniere-execution/` returns the last run; the error text only for administrators. | D17, D18 |
| S1 | The page lists the alerts with days left and lead-time tag, filters by type and state, and shows « Dernier calcul le … », red after a failed run. | D17 |

## 3. Run checks **(asked)**

| # | Check | Decision |
| --- | --- | --- |
| R1 | **Idempotent re-run**: two runs on the same day leave the alerts unchanged the second time (no row created, changed or closed); a run the next day adds only the newly reached lead times and closes vanished deadlines. | D12 |
| R2 | **Fixed query count**: a run's query count is the same with 10 and 100 deadlines, and with the 500 agents of `create_load_agents`; that run finishes in under 10 seconds locally. | D13 |
| R3 | **Worker end to end**: on the scratch servers, `planifier_alertes` enqueues the task, `db_worker` picks it up, alerts appear and the « Dernier calcul » line updates. | D1, D2 |
| R4 | **Failure is visible**: a run made to fail (a test calculator raising, on the scratch database) shows `echouee` on the page in red and its error to the administrator; the next run succeeds and the line turns back to normal. | D15, D17 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Administration du personnel and Direction RH users see the « Alertes » menu entry and the child alerts. |
| P2 | A user in no recipient group (e.g. Rémunération, Auditeur by default) sees no menu entry and gets `403`; anonymous gets `401`. |
| P3 | Adding a group to the type gives its users the alerts on the next request; editing types needs the reference data permission and gives no alert access. |

## 5. Browser walkthrough **(asked)**

On the **scratch servers** (`backend-scratch`, `frontend-scratch` and `worker-scratch`, database
`syrh_walkthrough`, rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and
`create_demo_agents`). Light and dark themes, a screenshot per step:

1. **Alerts after a run**: as the Administration du personnel demo user, open « Alertes »: the
   demo child within 30 days shows with its 90-day and 30-day alerts, the one within 90 days
   with its 90-day alert; « Dernier calcul le … » shows today.
2. **Worker**: run `planifier_alertes`; the worker log shows the task, the line updates (R3).
3. **Resolution**: record and validate the end of one child's dependant status; after a run its
   alerts show as resolved under the « Résolues » filter.
4. **Failure**: the failing run of R4 shows in red; as administrator its error is readable.
5. **Alert type**: as administrator, change the lead times of « Enfant atteignant la limite
   d'âge » to 120, 60 and 30 days; after a run the new lead time appears.
6. **Not a recipient**: as Rémunération, no « Alertes » entry; the URL gives the access page.
   Phone width.

## 6. Documentation **(asked)**

- `deploy/syrh-worker.service`, `deploy/syrh-alertes.service` and `deploy/syrh-alertes.timer`;
  `docs/deployment.md` covers installing them, reading the last run and rerunning a day.
- User guide section « Alertes » with screenshots; `user-guide.html` rebuilt.
- Roadmap 4.1 ticked; tech stack updated (job stack in place, decision removed from « not yet
  taken »); changelog updated; findings in `requirements.md`.
