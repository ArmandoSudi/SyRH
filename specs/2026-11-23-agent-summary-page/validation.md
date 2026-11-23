# Agent summary page — validation

How to know phase 2.10 is done and `feature/agent-summary-page` can be merged. All parts must
pass: quality gates, automated tests for every acceptance criterion, the walkthrough, the checks
and the user guide. **(asked)**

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

### Age and seniority

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Age is the completed years: one less the day before the birthday, one more on it; a 29 February birthday is reached on 1 March in a common year and on 29 February in a leap year. | D2 |
| A2 | Seniority is 0 years 0 months 0 days on the hiring day, `null` the day before and without contract; correct across month ends and leap days. | D3 |
| A3 | A gap between two contracts counts; after the last contract ended, seniority stops at its end; a future first contract gives `null`. | D3 |
| A4 | `GET /api/agents/<id>/` returns `age` and `anciennete` on today; the list response does not. No migration is added. | D1, D4 |

### Timeline data

| # | Criterion | Decision |
| --- | --- | --- |
| T1 | Each event carries its kind, effective date, the fields of what changed and its pieces state, newest first. | D5, D6 |
| T2 | The number of queries does not grow with the number of events. | D6 |

### Screen

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | The header shows name, matricule, status, age, seniority and hiring date; seniority reads "n ans m mois" with correct singulars, "moins d'un mois", or a dash. | D7 |
| V2 | Poste actuel, Identité and Coordonnées show the detail's data; missing contact details read "Non renseignées". | D7 |
| V3 | The Compte bancaire card, and its request, appear only for a user opening `paie`. | D8 |
| V4 | The timeline groups an event's rows, newest first, each with what changed and its pieces state. | D5, D6 |
| V5 | List rows open `/agents/<id>`; the summary links to the Pièces page and back. | D9 |
| V6 | An unknown id shows "Agent introuvable"; a user without the `agents` module gets "Accès refusé". | D10 |
| V7 | "Imprimer" calls the browser's print. | D11 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.carriere`, open **Agents**, click a demo agent with a promotion and a
   mutation: the summary opens.
2. Header: age and seniority match a hand count from the birth and hiring dates.
3. **Poste actuel**: the unit with its parents, the function, grade and échelon, the contract in
   force.
4. **Chronologie**: Engagement at the bottom with its assignment and classification grouped,
   then Mutation, Promotion, newest at the top; each with its pieces state.
5. No **Compte bancaire** card. Click **Pièces**: the Pièces page of that agent; follow the link
   back.
6. Sign in as `demo.remuneration`: the same agent shows the **Compte bancaire** card.
7. Open `/agents/999999`: "Agent introuvable".
8. Click **Imprimer**: the preview shows the cards only, in light colours, with the footer.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Least privilege**: as `demo.carriere`, the browser's network tab shows no request to
  `comptes-bancaires/`.
- **Access**: as a user without the `agents` module, `/agents/<id>` shows "Accès refusé" and
  `GET /api/agents/<id>/` answers `403`.
- **Light and dark themes, tablet width (768 px)**: the summary of an agent with and without
  contact details, and with a long timeline.
- **Print preview** (Chrome, A4 portrait), started from the dark theme: light colours, no menu
  or buttons, no card split across pages where it fits on one.

## 5. User guide

- `docs/user-guide.md` has "Consulter la fiche d'un agent" under Agents with light-theme
  screenshots taken by `docs/capture_screenshots.py`; "Rechercher un agent" says a row opens the
  summary; `user-guide.html` is rebuilt.

## 6. Definition of done

- [ ] Parts 1 to 5 pass.
- [ ] Nothing listed as out of scope slipped in: no editing, no server PDF, no suspension in the
      seniority, no dependants, no validation status.
- [ ] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [ ] `tech-stack.md` names `durees.py`.
- [ ] **2.10 Agent summary page** is ticked in `roadmap.md`.
- [ ] `/changelog` has been run on the branch.
- [ ] The branch is one reviewable change, per the roadmap's working rules.
