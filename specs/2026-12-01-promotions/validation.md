# Promotions — validation

How to know phase 3.1 is done and `feature/promotions` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the access checks and the browser
walkthrough. **(asked)**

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

### The record

| # | Criterion | Decision |
| --- | --- | --- |
| R1 | A classification is saved with its decision reference and date, audited with its author, never deleted. | D1 |
| R2 | A higher catégorie, a higher grade in the same catégorie, and a higher échelon in the same grade are accepted; an equal or lower classification is refused on `echelon` with a French message. | D3 |
| R3 | The hiring classification and imported rows are not checked against a predecessor. | D3 |
| R4 | A promotion entered through the workflow without its decision is refused; an advancement without one is accepted; one decision field without the other is refused by the model and the database. | D4 |
| R5 | A retroactive and a future effective date are accepted; a decision date in the future is refused; an effective date outside a contract is refused. | D5 |
| R6 | A change dated before the agent's latest classification is refused. | D6 |
| R7 | A second change while one is draft, submitted or awaiting approval is refused, naming it; a rejected one does not block. | D7 |

### Event and workflow

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | A grade change opens a `promotion` operation in `brouillon`, an échelon change an `avancement` one; correcting a draft from one kind to the other switches the type. | D2, D8 |
| E2 | Submitting a promotion without its Décision piece is refused; with it, it goes to `a_approuver`. An advancement goes to the superior with no approval step. | D9, D10 |
| E3 | Before validation, and before its effective date, `classement_au()`, the summary and the list show the previous classification; from the effective date once validated, the new one. | D11 |
| E4 | The timeline shows the Promotion or Avancement with its decision reference and date; the Pièces page lists its required piece. | D15 |

Pay amounts and back-pay are not checked here: they wait for phases 6.2 and 6.14. **(asked)**

### API and screens

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | The classification endpoint lists the history with old classification, kind, decision and workflow status; create and partial update return per-field French errors. | D12, D14 |
| A2 | A submitted or validated row cannot be changed through the API; a draft or rejected one can, by its author. | D13 |
| S1 | The Carrière card lists the history newest first; the "Nouveau classement" button and edit action appear only with the permission. | D14 |
| S2 | The dialog offers only échelons open on the effective date and ranked above the current one, and requires the decision when the grade changes. | D3, D4, D14 |

## 3. Access checks **(asked)**

Each covered by an automated test:

| # | Check |
| --- | --- |
| P1 | Gestion de carrière creates and corrects a classification change; every other profile gets `403` on writes. |
| P2 | Profiles reading the agent record read the classification history and its decision; an anonymous request gets `401`. |
| P3 | The author cannot validate their own change; their superior can; the Direction RH approves a promotion. |
| P4 | Every create, correction and decision is in the audit log with its author, old and new value, visible to audit readers of the `agents` module. |

## 4. Browser walkthrough **(asked)**

On the demo data (`create_demo_*` commands), with the dev server, in light and dark themes, with a
screenshot of each step:

1. As a Gestion de carrière attaché de bureau, open an agent's summary: the Carrière card shows the
   history and the current classification.
2. Click "Nouveau classement", pick a lower échelon: it is not offered; pick a higher grade without
   a decision: the decision fields are flagged.
3. Save a retroactive promotion with its decision; attach the Décision on the Pièces page; submit.
4. As the chef de bureau, validate it: it moves to "À approuver". As the Direction RH, approve it.
5. Back on the summary: the new grade is current, the timeline shows the Promotion with its
   decision, the card shows old → new.
6. Record an échelon advancement without a decision: it is accepted and goes to the superior only.
7. Try a second change while one is pending: refused with the message of D7.
8. At a narrow width, the card and dialog stay usable without horizontal scroll.

## 5. Not checked here **(asked)**

- The data import template keeps its columns; imported classifications have empty decision fields
  and count as validated, as before.
