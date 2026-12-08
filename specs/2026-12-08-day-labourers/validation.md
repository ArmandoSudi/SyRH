# Day labourers — validation

How to know phase 5.9 is done and `feature/day-labourers` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the walkthrough and the documentation.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip, plus Prettier:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |
| Frontend format | `cd frontend && npx prettier --check src` |

## 2. Acceptance criteria **(asked)**

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | **Register and engagements**: required fields, a positive rate, a closed service and a last day before the first refused; two engagements of a person may not overlap, extensions included; a same name and birth date is shown; validation by the superior, never the author; a new last day counts once validated, one pending at a time, never before a day worked; cancellation refused once a day is worked; nothing deleted, every change audited; in no agent list, count or statement. | D1 to D7 |
| A2 | **Days and statement**: a day outside a validated engagement or in the future refused, and then nothing saved; amounts to the cent, with two engagements at different rates in a month; the lines do not change once submitted; month order, one pending, a rejected month sent again; a day added or removed late comes once, in the next statement, at its own rate; the Excel file matches; one statement under concurrent submissions. | D9 to D14 |
| A3 | **Hiring**: identity filled in, both files linked in one transaction; a second hiring, a contract on or before the last day worked, and a hiring with an entry pending refused; afterwards no new engagement and no day from the contract's start. | D15, D16 |
| A4 | **Access and privacy**: each profile's reading, entry, rates, grid, statement, documents, contact details and hiring, in the API's answers and in the audit log; documents encrypted on disk, withdrawn and never deleted. | D8, D18 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo accounts: steps 1 to 4 through the API where that is enough,
steps 5 to 8 on screen.

1. As `demo.personnel`, enter a day labourer and an engagement; `demo.chef-personnel` validates it;
   the author may not.
2. Extend it, then end it early; an end before a day worked is refused.
3. Submit a month, validate it, change one of its days: the difference is in the next month.
4. Each profile's access, the rates above all.
5. « Journaliers »: the filters, a duplicate name at entry, a document, « Validations ».
6. « Jours prestés »: tick, save, submit, the Excel file.
7. « Engager » as `demo.carriere`: the form filled in, the agent created, the two pages linked.
8. The pages in light and dark themes and at phone width, the grid included.

## 4. Documentation

- User guide: the register, the grid, the statement, corrections and hiring, with screenshots;
  `user-guide.html` rebuilt.
- `docs/deployment.md`: `create_demo_journaliers` in the demo loop.
- Findings in `requirements.md`, 5.9 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
