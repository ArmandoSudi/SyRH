# Absence types — validation

How to know phase 5.1 is done and `feature/absence-types` can be merged. All parts must pass:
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

## 2. Acceptance criteria **(asked)**

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | **The seven seeded types**: after `migrate`, the seven codes exist, open from the migration day, with the pay effect, maximum duration, leave and validation flags of the D8 table; `CMD` and `ODM` are linked when open that day, no document type is created, and an existing code is not duplicated. | D8, D9 |
| A2 | **Rule consistency**: a maximum duration is positive and comes with its unit (and the reverse); a type counting against leave is « Rémunérée »; a piece outside its document type's period is refused; each refusal answers `400` with a French message on the field. | D2, D4 to D6 |
| A3 | **Permissions and audit**: every Référentiels reader lists the types; only the reference editors create, change and close them, others get `403`; anonymous `401`; every change writes an audit entry; no delete (`405`). | D10 |
| A4 | **Dating**: a type closed on a date is not in the open list from that date; two types with the same code on overlapping periods are refused; a successor with the same code from the closing date is accepted. | D1 |
| A5 | **The tab**: lists the types with their effect in words, adds, edits and closes one, shows the API's errors under the fields, and is read only for readers. | D11 |

## 3. Walkthrough on the scratch servers **(asked)**

On the scratch database with the demo data, backend and frontend running:

1. As a reference editor: the « Absences » tab lists the seven types as in D8.
2. Change « Absence autorisée » to « Non rémunérée », then back; the audit log shows both.
3. Try a type counting against leave that is « Non rémunérée »: the French error shows.
4. Close « Congé de circonstance » today and open a successor with the same code from tomorrow;
   the « Types d'absence au » date shows the closed one today and its successor tomorrow.
5. As a reader without editing rights: no add, edit or close button.
6. Dark theme and phone width.

## 4. Documentation **(asked)**

- `docs/user-guide.md`: the « Types d'absence » subsection with screenshots; `user-guide.html`
  rebuilt.
- `specs/roadmap.md`: 5.1 ticked; `specs/tech-stack.md` if something changed.
- `CHANGELOG.md`: through the changelog skill.
- Findings recorded in `requirements.md`.
