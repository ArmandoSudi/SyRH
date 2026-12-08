# Overtime — validation

How to know phase 5.6 is done and `feature/overtime` can be merged. All parts must pass:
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
| A1 | **Splitting hours**: a weekday evening is split between day and night; a Saturday is a working day; a Sunday and a holiday take all their hours, night included, and a holiday on a Sunday counts as a holiday; work past midnight is split when it enters a Sunday, a holiday or the next month; the minutes of the bands add up to the length of the work; a night period or a rate changed from a date applies from that date only. | D1 to D4, D6 |
| A2 | **Entry and ceiling**: refused without the authorisation's date, name or document at submission, or with a date after the work; refused in the future, over 12 hours, off the 15-minute steps, over another entry, out of contract, during a suspension or an absence, and an absence over an entry refused too; several agents saved and submitted together, or none, with each refused agent named and a copy of the document in each file; no ceiling, no approval; the hour that passes it needs the Direction RH with its reason, pending entries included, cancelled and rejected ones left out, and the decision is kept. | D5, D7 to D11, D13 |
| A3 | **Statement**: minutes per agent, month and band frozen at submission; pending entries listed and left out; an entry added late or cancelled, and a holiday added late, corrected once in the next statement; hours of a month validated without overtime come as a correction; the days of absence are unchanged. | D15 to D17 |
| A4 | **Access**: Administration du personnel and its chef enter, correct and cancel, the others get `403`; readers of agent files read; only reference editors change the rates; no work description or document on the statement; every change audited, deletion refused. | D3, D10, D18 |

## 3. Walkthrough **(asked)**

On the scratch servers with the demo accounts: steps 1 to 6 through the API where that is enough,
steps 7 and 8 on screen.

1. Référentiels: the rates, the night period, the ceiling.
2. As `demo.personnel`, enter a weekday evening into the night: the split; `demo.chef-personnel`
   validates it, no approval.
3. Enter a Saturday night into Sunday, and a holiday: each band.
4. Pass the ceiling: after `demo.chef-personnel`, the entry reaches `demo.direction` with its
   reason; approve it.
5. Cancel a validated entry of last month: the correction shows in this month's statement.
6. Submit and validate the statement; read it as Rémunération; refused entry for other profiles.
7. « Ajouter des heures » for several agents: the preview, the warning, a refused agent, then the
   save; the entries reach « À valider ».
8. The page, the dialog, the card and the statement in light and dark themes and at phone width.

## 4. Documentation

- User guide: the rates and parameters, entering overtime, the bands, the ceiling, the fiche's card,
  overtime in the statement and its new name, with screenshots; `user-guide.html` rebuilt.
- `docs/deployment.md`: `create_demo_heures_sup` in the demo loop.
- Findings in `requirements.md`, 5.6 ticked in `specs/roadmap.md`, `CHANGELOG.md` updated.
