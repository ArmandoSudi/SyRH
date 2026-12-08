# Interns — validation

How to know phase 5.8 is done and `feature/interns` can be merged. All parts must pass: quality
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
| A1 | **Register and dates**: required fields; a last day before the first, a closed type or unit and a supervisor out of service refused; two internships of an intern may not overlap, extensions included; a same name and birth date is shown; validation by the superior, never the author; a validated internship no longer changes; an extension or early end counts only once validated, one pending at a time; cancellation with a reason, refused after the certificate; each status; nothing deleted, every change audited; interns in no agent list or count. | D1 to D8 |
| A2 | **Alert and certificate**: the alert opens at each lead time, follows an extension and closes on a cancellation or early end; alerts about agents unchanged; the certificate refused before the last day, without validation or with a change pending; one number per internship, in order, one series per year, the same when printed again, unique under concurrent issues. | D12 to D14 |
| A3 | **Allowances and hiring**: full and partial months to the cent, an internship over two months, changed, cancelled or without allowance; the total and the Excel file match; hiring fills in the identity and links both files, in one transaction; a second hiring, a new internship afterwards and a contract starting too early refused. | D15 to D18 |
| A4 | **Access**: each profile's reading, entry, amounts, documents, contact details and hiring, in the API's answers and in the audit log; documents encrypted on disk, withdrawn and never deleted. | D11, D19 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo accounts: steps 1 to 5 through the API where that is enough,
steps 6 to 9 on screen.

1. As `demo.personnel`, enter an intern and an internship with an allowance; `demo.chef-personnel`
   validates it; the author may not.
2. Extend it, then end it early: the dates move only once validated.
3. Run the alert calculation: « Fin de stage » at 30 and 7 days; an extension moves it.
4. The certificate refused before the last day, then issued and printed again with its number.
5. « Primes du mois » for a full and a partial month, as Rémunération; refused for other profiles.
6. « Stagiaires »: the filters, a duplicate name at entry, the intern's page, a document added and
   withdrawn; « Validations » and « Alertes » with an intern.
7. The certificate printed on A4.
8. « Engager » as `demo.carriere`: the form filled in, the agent created, the two pages linked.
9. The pages in light and dark themes and at phone width.

## 4. Documentation

- User guide: the types of internship, the register, changes, documents, the alert, the certificate,
  the allowances and hiring, with screenshots; `user-guide.html` rebuilt.
- `docs/deployment.md`: `create_demo_stagiaires` in the demo loop.
- Findings in `requirements.md`, 5.8 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
