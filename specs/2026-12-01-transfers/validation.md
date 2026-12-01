# Transfers and function changes — validation

How to know phase 3.2 is done and `feature/transfers` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the access checks and the end-to-end browser
walkthrough. **(asked)**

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

### The record

| # | Criterion | Decision |
| --- | --- | --- |
| R1 | An assignment is saved with its decision, audited with its author, never deleted; half a decision is refused by the model and the database. | D1 |
| R2 | A change of unit, of function, or both is accepted and labelled accordingly; the same unit and function as the previous assignment is refused. | D2 |
| R3 | A change without its decision is refused; rows outside the workflow need none. | D3, D7 |
| R4 | Retroactive and future effective dates accepted; a decision in the future refused; outside a contract refused. | D4 |
| R5 | A change dated before the latest assignment is refused; a second change while one is in progress is refused, a rejected one does not block. | D5, D6 |
| R6 | The 3.1 promotion tests still pass after the shared rules are factored out. | — |

### One holder per post

| # | Criterion | Decision |
| --- | --- | --- |
| H1 | A second chef de service (or chef de bureau, directeur) of a unit on the same date is refused on `fonction`, naming the holder, by transfer and at hiring. | D8, D9 |
| H2 | Once the outgoing holder's transfer is recorded (pending or validated), the post is free from its date; a rejected assignment does not hold the post. | D8 |
| H3 | Attachés de bureau and functions without a level are never limited; scripts are not checked. | D9 |

### Event, workflow and API

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | A change opens a Mutation operation in `brouillon`; submission without the Décision is refused; validation by the superior ends it, with no approval step. | D10 |
| E2 | The new post counts in the summary, the list and the circuit only once validated and from its effective date. | D12 |
| E3 | After a validated transfer of a chef de bureau, an entry submitted earlier is validated by the new holder, not the old one. | D11 |
| E4 | The timeline shows the Mutation with its decision. | D15 |
| A1 | The endpoint lists the history with previous unit and function, kind label, decision and status; create and correct return per-field French errors; a submitted row cannot be changed. | D13, D14 |
| S1 | The Carrière card shows Postes and Classements; buttons and corrections appear by permission; a change in progress greys out "Nouvelle affectation". | D6, D14 |
| S2 | The dialog shows the current post, offers units and functions open on the effective date, and shows the server's messages under their fields. | D14 |

## 3. Access checks **(asked)**

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects; every other profile gets `403` on writes. |
| P2 | Readers of the agent record read the history; anonymous gets `401`. |
| P3 | The author cannot validate their own change; their superior can. |
| P4 | Every create, correction and decision is in the audit log with its author. |

## 4. Browser walkthrough, end to end **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users` and `create_demo_agents`), so the dev database is left
as it is. **(asked)** Light and dark themes, a screenshot per step:

1. As `demo.carriere`, open an agent's summary: the Carrière card shows Postes and Classements.
2. "Nouvelle affectation": the same unit and function is refused; a chef post already held is
   refused, naming the holder.
3. Record a transfer with its decision, attach the Décision on the Pièces page, submit.
4. As `demo.chef-bureau-carriere`, validate it in Validations.
5. Back on the summary: the new post is current, the timeline shows the Mutation with its
   decision, the card shows old → new.
6. A second change while one is pending is refused (greyed out with its reason).
7. At phone width, the card and dialog work without horizontal scroll.
