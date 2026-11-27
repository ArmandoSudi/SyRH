# End of dependant status — validation

How to know phase 2.14 is done and `feature/end-of-dependant-status` can be merged. All parts must
pass: quality gates, automated tests for every acceptance criterion, the walkthrough, the checks and
the user guide. **(asked)**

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
| R1 | An end is saved for a wife or a child with its cause and date, audited, never deleted. | D1 |
| R2 | A divorce for a child, a marriage for a wife, an end for both or neither are refused, by the model and the database. | D2 |
| R3 | A second end, an end of a draft dependant or of another agent's dependant are refused. | D3 |
| R4 | A date in the future or before the dependant's start is refused on its field. | D4 |
| R5 | A second wife is refused while the first has no validated end, and allowed after it, with a marriage after that end. | D10 |

### Workflow and the dependants in force

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | The end is a Fin de qualité de dépendant event, on the timeline and the Pièces page, requiring the piece of its cause. | D5, D6, D15 |
| E2 | Submission is refused without that piece; a submitted end is frozen; it goes to the superior with no approval by default. | D6, D7 |
| E3 | A dependant is in force until its validated end; an end under validation leaves it in force. | D8 |
| E4 | A child is in force the day before its 25th birthday, not on it; with no parameter value, it stays in force. | D9 |
| E5 | The number of queries of the agent detail and the events does not grow with the ends. | D12 |

### API and screens

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | Administration du personnel and its chef de service record and correct an end; others get `403`; every Agents reader sees it. | D11, D12 |
| V2 | Correcting is refused once submitted and allowed after a rejection. | D12 |
| V3 | **Fin de qualité** shows only on a validated dependant without an end, to those who may add; the dialog offers only the causes allowed. | D13 |
| V4 | An ended dependant shows its cause and date; a child past the limit shows « 25 ans révolus le … ». | D13 |
| V5 | The deadlines list and the dashboard card show the children in force reaching the limit within 90 days, soonest first, and nothing else. | D14 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.personnel`. The dashboard shows **Enfants atteignant 25 ans** with the demo
   child.
2. Open `ARPTC/0001/2008`: **Fin de qualité** on a child; choose the child's marriage and a date:
   the child shows the end as "Brouillon", the timeline shows Fin de qualité de dépendant.
3. **Soumettre**: refused, the Acte de mariage is missing; attach it, submit: "Soumise".
4. As `demo.chef-personnel`: reject with a reason; as `demo.personnel`, correct the date and
   submit again; as `demo.chef-personnel`, validate: the child is shown as ended.
5. Open the agent with the divorced wife: she shows as ended; **Ajouter l'épouse** is offered
   again; add a new wife married before the divorce: refused; after it: accepted.
6. As `demo.carriere`: the ends are visible, without **Fin de qualité**.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Integrity**: in the admin, an end with the wrong cause, or a second end, is refused with the
  French message.
- **Light and dark themes, tablet width (768 px)**: the summary with ended dependants, the dialog
  with errors, the dashboard card.

## 5. User guide

- `docs/user-guide.md` has "Mettre fin à la qualité de dépendant" and the dashboard card, with
  light-theme screenshots taken by `docs/capture_screenshots.py`; `user-guide.html` is rebuilt.

## 6. Definition of done

- [ ] Parts 1 to 5 pass.
- [ ] Nothing listed as out of scope slipped in: no notifications, no allowances, no entry for
      the 25-year end, no reinstatement.
- [ ] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [ ] `tech-stack.md` describes the dependants in force.
- [ ] **2.14 End of dependant status** is ticked in `roadmap.md`.
- [ ] `/changelog` has been run on the branch.
- [ ] The branch is one reviewable change, per the roadmap's working rules.
