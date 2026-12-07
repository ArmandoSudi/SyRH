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
| A1 | **Entitlement**: a full year of service earns 12 days at the default parameters; a contract starting or an exit in the year earns only its whole months; a suspension that does not count for seniority earns nothing for its months; the seniority bonus adds 1 day at 5 years and 2 at 10, in proportion to the months; days earned to date differ from the year's entitlement mid-year; a changed parameter changes the result from its opening date. | D5 to D7 |
| A2 | **Working days**: a leave over a weekend and a holiday counts only Monday to Friday days that are not holidays; a holiday with a year counts only that year, a closed one no longer counts; a leave across New Year splits between the two years; a shortened leave counts to its actual end; a rejected or cancelled one counts nothing; a leave awaiting validation counts. | D1, D3, D4 |
| A3 | **Carry-over**: untaken days move to the next year and are taken first; what remains of them on 31 December of that year is lost and reported as lost; a negative balance carries as negative; the opening balance replaces the carry into its year and nothing before it is computed. | D8 to D10 |
| A4 | **Beyond the balance**: a leave within the balance stops at the superior; a leave beyond it needs the Direction RH's approval at submission, whatever the rule, and keeps that decision; the other leave validated or awaiting validation and the opening balance change the result. | D11, D12 |
| A5 | **Opening balance and access**: Administration du personnel and its chef record it, through the circuit, audited, one per agent, never deleted (`405`); other profiles read balances but cannot record (`403`); reference editors alone edit holidays. | D10, D13 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo data, as `demo.personnel`, `demo.chef-personnel` and
`demo.direction`:

1. Référentiels → « Jours fériés »: the seeded holidays; add a one-off holiday this year.
   « Paramètres »: the two leave parameters.
2. An agent's fiche, « Congé annuel » card: the terms of the balance for this year and the last;
   the bonus for an agent past 5 years of seniority.
3. Record a « Solde initial » for an agent without one; submit it; validate it as
   `demo.chef-personnel`; the balance changes.
4. Record a congé annuel within the balance over a weekend and the one-off holiday: the dialog
   counts working days and the balance after; submit; `demo.chef-personnel` validates, no
   approval.
5. Record a congé annuel beyond the balance: the dialog and the card warn; submit; it reaches
   `demo.direction` after `demo.chef-personnel`; approve it; the balance goes negative.
6. Shorten and cancel a validated leave: the days come back.
7. « Planning des congés »: choose a service and a month; the leave validated and awaiting
   validation; weekends and holidays shaded; previous and next month; a row opens the fiche.
8. Dark theme and phone width on the card, the dialog and the planning.

## 4. Documentation

- User guide: the « Jours fériés » tab, the two parameters, the « Congé annuel » card, the
  balance in the dialog, leave beyond the balance, the planning page, with screenshots;
  `user-guide.html` rebuilt.
- `docs/deployment.md`: `create_demo_conges` in the demo loop.
- Findings in `requirements.md`, 5.3 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.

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
