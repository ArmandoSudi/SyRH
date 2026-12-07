# Annual leave — validation

How to know phase 5.3 is done and `feature/annual-leave` can be merged. All parts must pass:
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
