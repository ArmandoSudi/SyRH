# Children — validation

How to know phase 2.13 is done and `feature/children` can be merged. All parts must pass: quality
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
| R1 | A child is saved with its identity, sex and birth, for a male or a female agent, several per agent, audited with its author, never deleted. | D1 |
| R2 | The same child under the same or another agent is refused with the message of D2. | D2 |
| R3 | A birth in the future, before 1900 or before the agent's birth is refused on its field; the agent cannot change. | D3, D5 |
| R4 | A child at or over the age limit is refused; without the parameter, it is accepted. | D4 |

### Event and workflow

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | The child is a Naissance event dated on the birth, with the Acte de naissance as required piece, on the timeline and the Pièces page. | D6, D7, D14 |
| E2 | Creating a child opens a Naissance operation in `brouillon`; submission is refused while the certificate is missing. | D8 |
| E3 | Submitted, the child and its pieces cannot change; it goes to the author's superior and, by default, needs no approval by the Direction RH. | D8, D9 |
| E4 | `Agent.enfants_valides()` returns only validated children, oldest first. | D10 |
| E5 | The number of queries of the agent detail and the events does not grow with the children. | D12 |

### API and screens

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | Administration du personnel and its chef de service add and correct a child; other profiles get `403`; every Agents reader sees the children in the detail. | D11, D12 |
| V2 | Correcting is refused once submitted and allowed again after a rejection. | D12 |
| V3 | The Dépendants card lists the wife then the children with age and status, or "Aucun dépendant enregistré". | D13 |
| V4 | **Ajouter un enfant** shows to those who may add, for a male or a female agent; **Corriger** only on a draft or rejected child. | D13 |
| V5 | The dialog sends the fields and shows the server's errors under each field. | D13 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.personnel`. Open a female agent: the Dépendants card offers **Ajouter un
   enfant**. Add a child: the card shows it as "Brouillon" with its age, the timeline shows
   Naissance.
2. Try **Soumettre**: refused, the Acte de naissance is missing. On the Pièces page, attach it;
   submit again: "Soumise".
3. Try adding the same child to another agent: refused with the matricule of the first.
4. Sign in as `demo.chef-personnel`: the Validations badge shows 1; reject with a reason.
5. As `demo.personnel`: **Corriger** the child (its place of birth), then submit again.
6. As `demo.chef-personnel`, validate: the card shows the child without a status tag.
7. As `demo.carriere`: the children are visible, without **Ajouter** or **Corriger**.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Integrity**: in the admin, adding a child already recorded, or one over the age limit, is
  refused with the French message.
- **Light and dark themes, tablet width (768 px)**: the summary with a wife and several children,
  the dialog with errors.

## 5. User guide

- `docs/user-guide.md` has "Enregistrer un enfant", and "Consulter la fiche d'un agent" describes
  the children on the Dépendants card, with light-theme screenshots taken by
  `docs/capture_screenshots.py`; `user-guide.html` is rebuilt.

## 6. Definition of done

- [ ] Parts 1 to 5 pass.
- [ ] Nothing listed as out of scope slipped in: no end of status, no alert, no adoption, no
      parent link, no school bonus.
- [ ] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [ ] `tech-stack.md` describes children as dependants under the workflow.
- [ ] **2.13 Children** is ticked in `roadmap.md`.
- [ ] `/changelog` has been run on the branch.
- [ ] The branch is one reviewable change, per the roadmap's working rules.
