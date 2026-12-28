# Pay items — validation

How to know phase 6.1 is done and `feature/pay-items` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the access checks, the migration on existing
data and the browser walkthrough **(asked)**.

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
| R1 | An item is saved with its labels, nature, mode, flags and order, audited under `paie`, never deleted; the code is in capitals and unique over overlapping periods. | D1, D2 |
| R2 | « Taux × base » without a base, a base on another mode, « Calculé par SyRH » without a role, a role on another mode: each refused by the model and the database, the French message on its field. | D4 |
| R3 | Two items open on the same day with the same role are refused; the same role on successive periods is accepted. | D5 |
| R4 | A successor at a date closes the item and keeps its fields; the item open on a day is the right one. | D1, D8 |
| R5 | The migration creates the sixteen items of D9 with their English labels, run twice without duplicates, and leaves an existing row unchanged. | D9 |
| R6 | The API lists the items open on a date, all of them with `toutes`, filtered by nature, sorted by nature then order then code. | D7, D10 |
| S1 | The page lists the items with their tags; the dialog shows the base for « Taux × base » and the role for « Calculé par SyRH » only; the server's messages show under their field. | D10 |
| S2 | The « Paie » menu entry opens the page for Rémunération and the Direction RH; the add and row actions show only with the edit rights. | D10, D11 |

## 3. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef create, correct, replace and close; the Direction RH reads and gets `403` on writes. |
| P2 | The Administrateur système, the Auditeur and the other services get `403` on reads and writes; anonymous gets `401`. |
| P3 | Every create, correction and closing is in the audit log with its author, shown to those who open Paie only. |

## 4. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error and creates the sixteen items.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. `sync_groups` gives Rémunération and its chef the new permissions.

## 5. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie » in the menu, the sixteen items with their tags; filter by
   « Retenue »; add an item « Prime exceptionnelle » in « Montant saisi »; try « Taux × base »
   without a base and see the message; replace « Avance sur salaire » at a date and see both rows.
2. As `demo.direction`: the same list, read-only.
3. As `demo.admin` and `demo.auditeur`: no « Paie » in the menu, and `/paie` refused.

Each step passes with no error in the browser console or the server log but the expected refusals.
