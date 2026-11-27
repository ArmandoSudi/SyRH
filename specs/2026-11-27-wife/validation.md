# Wife — validation

How to know phase 2.12 is done and `feature/wife` can be merged. All parts must pass: quality
gates, automated tests for every acceptance criterion, the walkthrough, the checks and the user
guide. **(asked)**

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
| R1 | A wife is saved with her identity and marriage date, audited with her author, never deleted. | D1 |
| R2 | A wife for a female agent is refused with the message of D2, by the model and the API. | D2 |
| R3 | A second wife for the same agent is refused, by the model and the database. | D3 |
| R4 | A marriage in the future or before either spouse's birth, and a birth in the future, are refused on their field; the agent cannot change. | D4 |

### Event and workflow

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | The wife is a Mariage event dated on the marriage, with the Acte de mariage as required piece, on the timeline and the Pièces page. | D5, D6, D12 |
| E2 | Creating a wife opens a Mariage operation in `brouillon`; submission is refused while the certificate is missing. | D7 |
| E3 | Submitted, the wife and her pieces cannot change; she goes to the author's superior and, by default, needs no approval by the Direction RH. | D7, D8 |
| E4 | `Agent.conjoint_valide()` returns the wife only once validated. | D7 |
| E5 | The number of queries of the agent detail and the events does not grow with the events. | D10 |

### API and screens

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | Administration du personnel and its chef de service add and correct a wife; other profiles get `403`; every Agents reader sees her in the detail. | D9, D10 |
| V2 | Correcting is refused once submitted and allowed again after a rejection. | D10 |
| V3 | The Dépendants card shows the wife and her status, or "Aucun dépendant enregistré". | D11 |
| V4 | **Ajouter l'épouse** shows only to those who may add, for a male agent without a wife; **Corriger** only on a draft or rejected wife. | D11 |
| V5 | The dialog sends the fields and shows the server's errors under each field. | D11 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.personnel`. Open a male agent without a wife: the Dépendants card offers
   **Ajouter l'épouse**. Add her: the card shows her as "Brouillon", the timeline shows Mariage.
2. Try **Soumettre**: refused, the Acte de mariage is missing. On the Pièces page, attach it;
   submit again: "Soumise".
3. Open a female agent: no **Ajouter l'épouse**.
4. Sign in as `demo.chef-personnel`: the Validations badge shows 1; reject with a reason.
5. As `demo.personnel`: **Corriger** the wife (her marriage date), then submit again.
6. As `demo.chef-personnel`, validate: the card shows the wife without a status tag.
7. As `demo.carriere`: the wife is visible, without **Ajouter** or **Corriger**.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Integrity**: in the admin, adding a second wife to an agent, or a wife to a female agent, is
  refused with the French message.
- **Light and dark themes, tablet width (768 px)**: the summary with and without a wife, the
  dialog with errors.

## 5. User guide

- `docs/user-guide.md` has "Enregistrer l'épouse d'un agent", and "Consulter la fiche d'un agent"
  describes the Dépendants card, with light-theme screenshots taken by
  `docs/capture_screenshots.py`; `user-guide.html` is rebuilt.

## 6. Definition of done

- [x] Parts 1 to 5 pass.
- [x] Nothing listed as out of scope slipped in: no children, no end of status, no husband, no
      second wife, no pay.
- [x] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [x] `tech-stack.md` describes dependants as event records under the workflow.
- [x] **2.12 Wife** is ticked in `roadmap.md`.
- [x] `/changelog` has been run on the branch.
- [x] The branch is one reviewable change, per the roadmap's working rules.
