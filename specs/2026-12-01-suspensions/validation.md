# Suspensions — validation

How to know phase 3.4 is done and `feature/suspensions` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the access checks and the
end-to-end browser walkthrough. **(asked)**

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

### The records

| # | Criterion | Decision |
| --- | --- | --- |
| R1 | A suspension and a reprise are saved with their decision, audited with their author, never deleted; half a decision and an end before the start are refused by the model and the database. | D1, D3, D5 |
| R2 | A suspension takes its kind from its type; the existing types get theirs by migration; a used type cannot change kind. | D2 |
| R3 | A period longer than the type's maximum is refused; a type without maximum accepts any end; a closed type, a first day outside any contract and a decision in the future are refused. | D3, D4 |
| R4 | Overlapping periods of one agent are refused, naming the other; adjacent ones are accepted. | D4 |
| R5 | A renewal must have the same type, start the next day, follow a validated period without reprise; one renewal beyond the type's limit is refused, naming it; a period is renewed once. | D6, D7 |
| R6 | A reprise ends the latest period of its chain, after its first day, early or late; one per period; no renewal after it. | D8, D10 |
| R7 | Entered through the workflow without its decision, a suspension or reprise is refused; rows outside it need none. | D5 |

### Event, workflow and API

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | A suspension opens an operation of its kind in `brouillon`, a reprise a Reprise de service; submission without the required piece is refused; the superior validates, no approval step. | D11 |
| E2 | The timeline shows each suspension, renewal and reprise with its details. | D12 |
| E3 | `suspension_au` returns a chain only once validated, from its first day to the day before its validated reprise, past the planned end included. | D8, D9, D13 |
| A1 | The endpoints list the chains with their periods and reprise, "en cours" and "reprise attendue"; create and correct return per-field French errors; a submitted row cannot be changed. | D18, D19 |

### Effects

| # | Criterion | Decision |
| --- | --- | --- |
| F1 | The status is Détaché or En disponibilité during a validated chain, past the end without reprise too, and back to En activité from the reprise; the list filter finds them. | D14 |
| F2 | A suspended chef de bureau neither validates nor approves; entries of their bureau go to the chef de service and come back after the reprise; a suspended agent cannot submit. | D15 |
| F3 | A suspended holder does not block appointing another chef; an interim of their post shows it vacant. | D16 |
| F4 | `beneficie_au` is False during a validated suspension and True outside it. | D17 |
| F5 | Pending or rejected suspensions and reprises change none of the above. | D13 |

### Screens

| # | Criterion | Decision |
| --- | --- | --- |
| S1 | The Carrière card shows Positions with periods grouped by chain, "En cours", "Reprise attendue" and the reprise. | D9, D19 |
| S2 | "Nouvelle suspension", "Renouveler" and "Reprise de service" appear by permission and state; the dialogs show the type's maximum and the server's messages under their fields. | D18, D19 |
| S3 | The summary header and the agent list show the new statuses. | D14 |

## 3. Access checks **(asked)**

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects; every other profile gets `403` on writes. |
| P2 | Readers of the agent record read suspensions and reprises; anonymous gets `401`. |
| P3 | The author cannot validate their own entry; their superior can. |
| P4 | Every create, correction and decision is in the audit log with its author. |

## 4. Browser walkthrough, end to end **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`), so
the dev database is left as it is. **(asked)** Light and dark themes, a screenshot per step:

1. As `demo.carriere`, open the demo agent en disponibilité: the Positions list shows the period
   and its renewal; **a second renewal is refused**, naming the limit. **(asked)**
2. Open the détaché demo agent: "Reprise attendue" is flagged.
3. As `demo.chef-carriere`, record a mise en disponibilité of `demo.chef-bureau-carriere`
   starting today, with its decision; attach the Décision and submit. (Entered by
   `demo.carriere`, it would go to the chef de bureau herself: see the findings.)
4. As `demo.direction` (the author's superior), validate it.
5. **Status and list filter** **(asked)**: her summary shows "En disponibilité"; the agent list
   filtered on that status finds her.
6. **Circuit skips the agent** **(asked)**: an entry by `demo.carriere` waiting for her now
   appears in `demo.chef-carriere`'s Validations and no longer in hers.
7. **Reprise** **(asked)**: record her reprise de service, submit and validate it; she is back
   "En activité" and back in the circuit.
8. At phone width, the card and dialogs work without horizontal scroll.
