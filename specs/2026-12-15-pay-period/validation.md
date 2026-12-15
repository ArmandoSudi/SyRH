# Pay period — validation

How to know phase 6.3 is done and `feature/pay-period` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the access checks, the migration on
existing data and the browser walkthrough **(asked)**.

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
| B1 | A month is opened once; a date other than the first day of a month is refused; a period is audited under `paie` and never deleted. | D1 |
| B2 | The first period may be any month; the next must be the month after the last; a second « Ouverte » month is refused. | D3 |
| B3 | A month starts only when the one before is closed; the next month can be opened, not started, while the current one is in the circuit. | D2, D4 |
| B4 | Submitting creates an operation without an agent; the chef validates, the Direction RH approves, and the month is « Clôturée » only then. | D5 |
| B5 | With the approval rule off, the chef's validation closes the month. | D5 |
| B6 | A rejected closing leaves the month « En cours » and open to changes; submitting again keeps the rejected row, marked `remplace`, with its reason. | D6 |
| B7 | A month that is « Ouverte », already submitted or closed cannot be submitted; of two submissions at the same time, one is refused. | D7 |
| B8 | `verifier_modifiable()` accepts a month « En cours » and refuses one that is « Ouverte », in the circuit or closed, each with its message. | D9 |
| B9 | Saving or deleting a closed period is refused, whoever asks. | D8 |
| S1 | The tab lists the months with their state, where the closing waits, and the decisions with the rejection reason. | D10 |
| S2 | Each button shows only with its right and in the state that allows it; a refusal shows its message. | D10, D12 |
| S3 | « Validations » shows the closing's month, links to « Périodes » for those who open Paie, and offers no « Soumettre » there. | D11 |

## 3. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef open, start and submit; the Direction RH reads and gets `403` on those writes. |
| P2 | The Administrateur système, the Auditeur and the other services get `403` on reads and writes; anonymous gets `401`. |
| P3 | The author cannot validate their own submission; a chef of another service can neither validate nor reject it. |
| P4 | The operation read by someone without Paie gives the month and no other pay data. |
| P5 | Opening, starting and submitting are in the audit log with their author. |

## 4. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the rule « Clôture de la paie » exists, on; existing operations
   are unchanged.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands create the periods and link the accounts; run twice, they change nothing.

## 5. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Périodes », the closed months and the one in progress; submit
   its closing; the buttons go. Open the next month; starting it is refused or not offered.
2. As `demo.chef-remuneration`: « Validations », reject the closing with a reason.
3. As `demo.remuneration`: read the reason, submit again.
4. As `demo.chef-remuneration`, validate; as `demo.direction`, approve: the month is
   « Clôturée » and offers no action.
5. As `demo.remuneration`: start the next month, now allowed.
6. As `demo.auditeur`: `/paie` refused.

Each step passes with no error in the browser console or the server log but the expected refusals.
