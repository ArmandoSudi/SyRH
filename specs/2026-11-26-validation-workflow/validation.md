# Validation workflow — validation

How to know phase 2.11 is done and `feature/validation-workflow` can be merged. All parts must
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

### Hierarchy and routing

| # | Criterion | Decision |
| --- | --- | --- |
| H1 | A function has an optional hierarchical level; a user is linked to at most one agent and an agent to at most one user. | D1, D2 |
| H2 | An attaché de bureau's entry goes to the chef de bureau of their bureau, a chef de bureau's to the chef de service, a chef de service's to the directeur. | D3 |
| H3 | A vacant level, or a superior without a user account, is skipped; two holders of the same level are both validators; a function without a level counts as attaché de bureau. | D1, D3 |
| H4 | A change of assignment reroutes a pending entry to the new superior. | D4 |
| H5 | A directeur, a user without an agent and an agent without an assignment cannot submit, with the message of D5. | D2, D5 |

### Workflow

| # | Criterion | Decision |
| --- | --- | --- |
| W1 | Only the transitions of D7 are possible; every other one is refused with a French message. | D7 |
| W2 | A rejection without a reason, or with a reason under 10 characters, is refused; a rejected entry can be resubmitted, and every decision stays in its history. | D6, D7 |
| W3 | The author never decides on their own entry, even when they hold a higher function. | D8 |
| W4 | With approval on, a validated operation goes to `a_approuver` and only a directeur approves it; with approval off, validation ends it; a directeur who validates also approves, in a single decision. | D9, D10 |
| W5 | Changing the approval rule applies to operations submitted afterwards, not to those already submitted. | D9 |
| W6 | A second decision on a step already decided is refused. | D11 |
| W7 | Every operation and decision is written to the audit log with its author. | D6 |

### Career events

| # | Criterion | Decision |
| --- | --- | --- |
| E1 | Hiring creates one Engagement operation in `brouillon` holding the contract, assignment and classification; rows added in the admin create or join an operation of their kind. | D12, D13 |
| E2 | Rows saved before this phase count as validated: no agent changes status, seniority or position after the migration. | D12, D14 |
| E3 | Until validated, an Engagement leaves the agent « Engagement à valider », without seniority; a mutation, promotion or renewal leaves the previous row in force. After validation, the new rows are in force. | D14, D15 |
| E4 | Pending rows still block an overlapping contract or a second assignment on the same date. | D14 |
| E5 | The rows of a submitted operation cannot be changed, in the API or the admin; a rejected operation's rows can. | D16 |
| E6 | Submitting, validating or approving is refused while a mandatory piece is missing; pieces cannot be attached or removed after submission. | D17 |
| E7 | The number of queries of the agent list, detail and events does not grow with the number of agents or events. | D14, D19 |

### API and screens

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | "À valider" lists only the operations the user may decide on now; "Mes saisies" lists the user's own operations; "Suivi" lists every pending one with step, service and days waiting, and answers `403` outside the Direction RH. | D18 |
| V2 | The menu badge shows the number of operations to validate and updates after a decision. | D20 |
| V3 | "Valider" asks for confirmation; "Rejeter" cannot be sent without a reason. | D20 |
| V4 | The summary's timeline shows each event's status and last rejection reason; "Soumettre" appears only to the author on a draft or rejected event; the header says when the hiring is not validated. | D19, D21 |
| V5 | The Pièces page disables attaching and removing on a submitted or validated event, with the reason. | D17, D21 |
| V6 | The agent list shows and filters « Engagement à valider ». | D15, D21 |
| V7 | The Direction RH changes the approval rule of a kind of operation; other profiles cannot. | D9 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.carriere` (attaché de bureau). Hire an agent. On the Pièces page, attach every
   mandatory piece. On the summary, the Engagement is a "Brouillon"; click **Soumettre**.
2. Before attaching the pieces, check on another hire that **Soumettre** is refused with the
   missing pieces named.
3. Sign in as `demo.chef-bureau-carriere`. The **Validations** badge shows 1. Open "À valider",
   follow the link to the summary and the pieces, come back and **Rejeter** with a reason.
4. As `demo.carriere`: "Mes saisies" shows the rejection and its reason. Correct the contract in
   the admin, then resubmit.
5. As `demo.chef-bureau-carriere`, **Valider**. The operation goes to "À approuver" (Engagement
   needs approval).
6. As `demo.direction`, open **Suivi**: the operation is shown with its step, service and days
   waiting. Approve it from "À valider". The agent list now shows the agent "En activité", and
   the summary shows their seniority.
7. As `demo.chef-carriere`, enter a mutation in the admin and submit it: it goes to
   `demo.direction`. As `demo.chef-carriere`, check that your own entry is not in your "À valider".
8. As `demo.direction`, turn off the approval for Engagement; hire and validate as chef de
   bureau: the operation ends at validation.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Author rule**: with the API, `demo.carriere` posting `valider/` on their own operation gets
  `403`.
- **Least privilege**: a user outside the Direction RH requesting `?boite=suivi` gets `403`;
  `demo.auditeur` sees operations and decisions in the audit log but cannot decide.
- **Integrity**: in the admin, changing a contract of a submitted Engagement is refused with
  « Cette saisie est en cours de validation. »
- **Light and dark themes, tablet width (768 px)**: the Validations page (each tab, the reject
  dialog), the summary with pending and rejected events, the Pièces page while locked.

## 5. User guide

- `docs/user-guide.md` has "Faire valider une saisie", "Valider ou rejeter une saisie" and
  "Suivre les validations", with light-theme screenshots taken by
  `docs/capture_screenshots.py`. "Engager un agent" and "Consulter la fiche d'un agent" mention
  submission and the statuses. The hiring screenshots show an `AR/0000/26` matricule.
  `user-guide.html` is rebuilt.

## 6. Definition of done

- [x] Parts 1 to 5 pass.
- [x] Nothing listed as out of scope slipped in: no deputies, notifications, thresholds,
      signature routing, in-app correction or cancellation.
- [x] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [x] `tech-stack.md` names `apps/validations`, `User.agent`, the hierarchy levels and the
      "in force means validated" rule.
- [x] `questions-ouvertes.md` notes the MVP assumptions built for `Q21`, `Q22` and `Q24` to `Q26`.
- [x] **2.11 Validation workflow** is ticked in `roadmap.md`.
- [x] `/changelog` has been run on the branch.
- [x] The branch is one reviewable change, per the roadmap's working rules.
