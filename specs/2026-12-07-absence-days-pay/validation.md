# Days of absence for pay — validation

How to know phase 5.5 is done and `feature/absence-days-pay` can be merged. All parts must pass:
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
| A1 | **Counting**: Saturdays count, Sundays and holidays do not; an absence over two months is split; a shortened one counts to its actual end; cancelled, pending and paid absences count nothing; a full month gives 26 in a month of 24 countable days and in one of 27, and 26 days of 27 give 25; two effects covering a month add up to 26; a changed parameter changes the result from its opening date. | D1 to D6 |
| A2 | **Statement and corrections**: figures are frozen at submission; the author cannot validate, and the chef's own statement goes to their superior; a rejected month is submitted again by another preparer with fresh figures, and the rejected one cannot be resubmitted; a gap, a future month and a second statement for a month are refused, two at the same time included; a pending absence warns without blocking; an absence entered late, shortened or cancelled gives plus or minus days in the next statement, once only; months before the first statement give none; an empty month can be submitted. Other operations still need an agent. | D7 to D13 |
| A3 | **Grid**: Friday, Saturday and Monday become one absence, Friday and Monday two; a holiday between two days joins them; one refused row saves nothing and says why; overlap, contract and suspension rules are those of the fiche; types with a piece, of sickness or maternity, or taken from annual leave are refused; the absences are submitted in the user's name. | D14 to D18 |
| A4 | **Access**: Administration du personnel and its chef submit and fill in the grid; Rémunération and the Direction RH read only (`403` on submission and entry); the other profiles get `403` on the page; no reason, birth date or piece in the answers; statements and lines are audited and never deleted. | D21, D22 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo accounts: steps 1 to 6 through the API where that is enough,
steps 7 and 8 on screen.

1. As `demo.personnel`, open last month: the validated statement and its frozen figures.
2. Open this month: the live days, the corrections for last month, the pending absence.
3. Submit it: the warning lists the pending absence.
4. As `demo.chef-personnel`, reject it with a reason; submit again as `demo.personnel`; validate.
5. Cancel an absence of the month: the frozen figures do not move.
6. Read the page as Rémunération; refused for a profile outside D21.
7. « Saisie du mois »: choose a service and a type, click days for several agents, over a Sunday
   included, save; the absences reach « À valider ».
8. The page and the grid in light and dark themes and at phone width.

## 4. Documentation

- User guide: the page, how days are counted, the statement and its corrections, the grid, the
  parameter, with screenshots; the « Maladie et maternité » section replaced; `user-guide.html`
  rebuilt.
- `docs/deployment.md`: `create_demo_releves` in the demo loop.
- Findings in `requirements.md`, 5.5 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
