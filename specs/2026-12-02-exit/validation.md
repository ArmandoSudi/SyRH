# Exit — validation

How to know phase 3.6 is done and `feature/exit` can be merged. All parts must pass: quality gates,
automated tests for every acceptance criterion, the access checks and the browser walkthrough.
**(asked)**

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
| R1 | An exit is saved with its reason, last day and decision, audited, never deleted; one per agent; half a decision refused by the model and the database. | D1, D2, D4 |
| R2 | A closed reason, a day outside any contract, a day before the agent's latest entry and a decision in the future are refused. | D3 |
| R3 | Submission needs the reason's piece. | D5 |
| E1 | An exit opens a Sortie operation; the superior validates, then the directeur approves; the author cannot validate. | D13, D14 |
| E2 | The timeline shows the Sortie with its reason and decision. | D15 |
| F1 | Entries dated after a pending or validated exit are refused for every event model; a rejected exit does not block; documents can still be added. | D7 |
| F2 | The status is « Sorti » from the day after a validated exit, ahead of every other, in the summary and the list filter; the default list hides the agent. | D8 |
| F3 | From the day after, the agent neither validates, approves nor submits and frees their post. | D9 |
| F4 | `beneficie_au` is False and seniority stops after the exit date. | D10 |
| F5 | From the day after a validated exit, the linked account cannot sign in and its open session is refused, with a French message. | D11 |
| F6 | A death lists the wife and children dependants on that day; another reason lists none. | D12 |
| F7 | Pending or rejected exits change none of F2 to F5. | D7 to D11 |
| S1 | The Carrière card shows the Sortie block by permission and state; the dialog shows the server's messages under their fields; the header shows « Sorti le … ». | D15 |

## 3. Access checks **(asked)**

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects; every other profile gets `403` on writes. |
| P2 | Readers of the agent record read the exit; anonymous gets `401`. |
| P3 | The author cannot validate; their superior validates and the directeur approves. |
| P4 | Every create, correction and decision is in the audit log with its author. |

## 4. Browser walkthrough **(asked)**

On the **scratch servers** (`backend-scratch` and `frontend-scratch`, database `syrh_walkthrough`,
rebuilt with `migrate`, `create_demo_users`, `create_demo_sorties` and `create_demo_agents`).
Light and dark themes, a screenshot per step:

1. **Retirement end to end** **(asked)**: as `demo.carriere`, record the retirement of an agent
   with its decision (last day yesterday), attach the decision and submit; `demo.chef-bureau-carriere`
   validates, `demo.direction` approves. The agent shows « Sorti », « Sorti le … », and leaves the
   default agent list; the status filter finds them.
2. **Entries blocked** **(asked)**: on that agent, adding a child and a transfer dated after the
   exit are refused, naming the exit.
3. **Death and ayants droit** **(asked)**: record the death of an agent with a wife and children;
   the exit lists them as ayants droit.
4. **Account refused** **(asked)**: record and validate the exit of an agent with a SyRH account
   (last day yesterday); that account can no longer sign in, with the French message.
5. At phone width, the card and dialog work without horizontal scroll.
