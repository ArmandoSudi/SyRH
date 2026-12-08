# Monthly attendance report — validation

How to know phase 5.7 is done and `feature/attendance-report` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the walkthrough and the
documentation.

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
| A1 | **Counting days**: weekends and holidays left out; an agent hired, gone, suspended or back during the month is expected only on their days in service; an absence over two months is split, a shortened one counts to its actual end, a cancelled, pending or rejected one not at all; present plus absent days equal the expected days; the current month stops today and a future one is refused. | D1 to D5, D8 |
| A2 | **Services and rate**: a transfer splits the days between two units; a unit includes those below it; « Sans service » completes the total; the rate uses only the types that count, with one decimal, and a dash without expected days; the starting values of the setting; the setting changed on a type in use changes a past month; the number of queries does not grow with the agents. | D6, D7, D9 to D11 |
| A3 | **Access**: the four profiles of « Présences » read the report and its file, the others get `403`; only reference editors change the setting, audited; no reason or document in the answer. | D16 |
| A4 | **Excel**: the two sheets hold the figures of the page, for the same month and service. | D14 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo accounts: steps 1 to 4 through the API, steps 5 to 7 on screen.

1. Last month's report as `demo.personnel`: one agent's days and one service's total, checked by hand.
2. An absence over a holiday and a weekend: only its expected days count.
3. Cancel a validated absence of last month: the agent's row and the rate change.
4. Read the report and its file as the Direction RH and the Auditeur; refused for other profiles.
5. Référentiels: « Compte dans l'absentéisme » changed on a type in use; the rate follows.
6. The page by agent and by service, with a service chosen; the Excel file opened; the printout.
7. The page in light and dark themes and at phone width.

## 4. Documentation

- User guide: the « Présences » page, how the days and the rate are counted, why they differ from
  « Relevé pour la paie », Excel and print, the setting, with screenshots; « Présences » taken out of
  the modules not built yet; `user-guide.html` rebuilt.
- Findings in `requirements.md`, 5.7 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
