# Maternity and sickness — validation

How to know phase 5.4 is done and `feature/maternity-sickness` can be merged. All parts must pass:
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
| A1 | **Maternity**: refused for a male agent; the last day is three months after the first minus one day, month ends and a leap year included, whatever last day is sent; a contract ending sooner sets the last day; birth dates refused on other types, outside three months, or in the future for the actual one; the actual date recorded after validation and audited; an early return still works. The type's nature is fixed once used, and the migration marks `MAL` and `MAT`. | D1 to D5 |
| A2 | **Sick leave cumul**: several certificates add up over 12 rolling months, across New Year, and days older than 12 months drop out; pending leave counts, drafts, rejected and cancelled leave do not, a shortened leave counts to its actual end; exactly six months stops at the superior, one day more over two certificates needs the Direction RH with its reason, whatever the rule; that decision is kept; a single absence over six months is refused. | D7 to D10 |
| A3 | **Monthly list**: a leave over two months is split with the right days in each; only validated leave shows; a shortened leave counts to its actual end and a cancelled one disappears; maternity reads « Transport non versé » and sickness « Retenue sur salaire »; the service filter includes sub-units; other absences are left out. | D11, D12 |
| A4 | **Access**: only Administration du personnel and its chef record absences and birth dates; birth dates are absent from the API for the profiles outside D6; the list answers `403` outside D13; Rémunération reads the list but neither birth dates nor a confidential certificate. | D6, D13 |
| A5 | **Alerts**: each opens at its lead time with its default recipients; the limit's due date follows earlier certificates; an early return moves the maternity alert; leaves with no working day between them count as one; a cancelled leave resolves its alert; the parameter changes the count. | D14 to D17 |

A5 was added to the four criteria chosen, since the three alerts are in this phase.

## 3. Walkthrough **(asked)**

Steps 1 to 7 on the scratch servers with the demo accounts, through the API where that is enough;
step 8 on screen.

1. Référentiels → « Absences »: the nature of « Maladie » and « Maternité ».
2. As `demo.personnel`, record a maternity leave for a female agent: the last day is computed;
   the type is not offered for a male agent. Submit; `demo.chef-personnel` validates; record the
   actual birth date.
3. Record a sick leave within the limit: the dialog shows the cumul; `demo.chef-personnel`
   validates, no approval.
4. Record one past six months of cumul: the dialog warns; after `demo.chef-personnel` it reaches
   `demo.direction` with its reason; approve it.
5. Shorten a sick leave: the cumul goes down.
6. « Maladie et maternité »: a leave over two months in each month, the effects on pay; open it
   as Rémunération; refused for a profile outside D13.
7. Run the alerts: the three kinds open for the demo agents, each for its recipients.
8. The dialog, the card and the page in light and dark themes and at phone width.

## 4. Documentation

- User guide: the nature of a type, maternity leave and birth dates, the sick leave cumul and
  approval, the « Maladie et maternité » page, the three alerts and the parameter, with
  screenshots; `user-guide.html` rebuilt.
- `docs/deployment.md`: `create_demo_maladies` in the demo loop.
- Findings in `requirements.md`, 5.4 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
