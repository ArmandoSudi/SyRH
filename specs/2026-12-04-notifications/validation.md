# Notifications — validation

How to know phase 4.4 is done and `feature/notifications` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the walkthrough and the
documentation; then the Milestone 4 pull request is opened.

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
| V1 | A user marks one of their alerts seen, twice without error; another user's view is unaffected; an alert of a type they do not receive answers `404`. | D1, D4 |
| V2 | « Tout marquer comme vu » marks every alert the user receives; the count drops to zero. | D2 |
| V3 | The count is the user's open alerts without a view; a past due or resolved one no longer counts; the list and count run in a fixed number of queries. | D3 |
| B1 | The bell shows the count (« 9+ » past nine), hides at zero and for non-recipients; the panel lists the ten latest open alerts, unseen first; a click marks seen and opens the page. | D5 |
| P1 | The page tags unseen alerts « Nouvelle »; « Marquer comme vue » and « Tout marquer comme vu » update the tag and the bell. | D6 |
| C1 | The dashboard card shows the unseen count and the five soonest open alerts for recipients, nothing for others; the child card and its endpoint are gone. | D7 |
| R1 | The preference is on by default, changed on « Mes préférences », and returned by `/api/auth/me/`. | D10 |

## 3. The email digest **(asked)**

| # | Criterion | Decision |
| --- | --- | --- |
| M1 | **Right recipients**: each user gets only the alerts of their types opened by the run; no email without new alerts, without an address, for an inactive account or with the preference off; nothing after a failed or skipped run. | D8–D10 |
| M2 | **Sent once**: a second run the same day sends nothing; a retry skips those already sent; a failed send is recorded on the run, does not undo the alerts, and the others are sent. | D11 |
| M3 | **French content**: subject and body in French, each alert's due date, type, agent, object and lead time, grouped by type, with the link built from `SYRH_URL`; text and HTML. | D12 |
| M4 | **Fixed query count**: building the digests costs the same number of queries for 10 and 200 recipients. | D14 |

## 4. Walkthrough on the scratch servers **(asked)**

On the scratch database with the demo data, backend, frontend and worker running:

1. As Gestion de carrière: the bell shows the count of the career alerts; the panel lists them;
   a click marks one seen and opens the page, where the others are tagged « Nouvelle »;
   « Tout marquer comme vu » empties the badge.
2. Another recipient of the same alerts (Direction RH) still sees them as new.
3. The dashboard card « Mes alertes » for a recipient; no card and no bell badge for Rémunération.
4. « Mes préférences »: turn the digest off for one account.
5. Make a new deadline appear, queue the run with `planifier_alertes`: the worker's console shows
   one digest per recipient with an email and the preference on, in French, none for the
   opted-out account; a second run sends nothing.
6. Dark theme and phone width (the panel fits a 375 px screen).

## 5. Documentation and the pull request **(asked)**

- `docs/user-guide.md`: the bell, « vue », the dashboard card, preferences, the daily email;
  screenshots; `user-guide.html` rebuilt.
- `docs/deployment.md`: the email settings and `SYRH_URL`, testing a send, troubleshooting.
- `specs/roadmap.md`: 4.4 ticked; `specs/tech-stack.md`: email and notifications.
- `CHANGELOG.md`: through the changelog skill.
- Findings recorded in `requirements.md`.
- After the local merge into `main`: one pull request for Milestone 4 (phases 4.1 to 4.4).
