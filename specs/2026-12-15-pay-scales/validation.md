# Pay scales — validation

How to know phase 6.2 is done and `feature/pay-scales` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the access checks, the migration
on existing data and the browser walkthrough **(asked)**.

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
| B1 | Each item gets the kind of scale of D2; a version for an item that takes none is refused. | D2 |
| B2 | A version is saved with its lines at once, audited under `paie`, never deleted; a second version of the same item on the same date is refused. | D1, D3 |
| B3 | The value in force on a day is that of the latest version on or before it, none before the first; correcting a version's date moves where it applies. | D1, D8 |
| B4 | An amount-per-grade version without a grade open on its date, with a closed grade, with a negative amount or twice the same grade is refused, the message naming the grade. | D4 |
| B5 | A rate outside 0 to 100 is refused under its field. | D5 |
| B6 | IPR brackets not rising, with a bound after the open one, or without an open last one are refused, the message naming the line; `valeur_au()` returns them in order. | D6, D8 |
| B7 | `valeur_au()` returns the amount of the grade asked for, and the new amount after a new version, so that a grade change reads the right one. | D4, D8 |
| B8 | The migration creates CNSS 5 %, SYN 2 % and family allowances 20 and 30 USD, run twice without duplicates. | D9 |
| S1 | The tab lists the items that take a scale, with their version in force or « À renseigner ». | D10 |
| S2 | The dialog shows the grid of the item's kind, prefilled from the version in force; the server's messages show under their field or line. | D10 |
| S3 | « Nouvelle version » and « Corriger » show only with the edit rights. | D11 |

## 3. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef create and correct versions; the Direction RH reads and gets `403` on writes. |
| P2 | The Administrateur système, the Auditeur and the other services get `403` on reads and writes; anonymous gets `401`. |
| P3 | Every version created or corrected is in the audit log with its author, shown to those who open Paie only. |

## 4. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error and creates the three fixed-rule versions (CNSS, SYN, family allowances).
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. `create_demo_baremes` fills the grade amounts and IPR brackets, and run twice changes nothing.

## 5. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Barèmes », the items with their version in force; open
   « Salaire de base » and its amounts by grade; add a version from 1 January 2027 with one
   amount raised; see both versions. Try IPR brackets that do not rise and see the message. Set
   the CNSS employer share, which was « À renseigner ».
2. As `demo.direction`: the same tab, read-only.
3. As `demo.auditeur`: `/paie` refused.

Each step passes with no error in the browser console or the server log but the expected refusals.
