# Validation workflow — plan

Task groups for roadmap phase 2.11, in this order:

1. the hierarchy data;
2. the workflow engine and its routing;
3. the career events under the workflow;
4. the API;
5. the screens;
6. demo data and the user guide;
7. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with
its tests passing and is committed on its own. **(asked)**

## 1. Backend: hierarchy data

1. `Fonction.niveau_hierarchique` (D1): choices directeur, chef de service, chef de bureau,
   attaché de bureau, empty allowed. Add the migration, the admin field and the reference API
   field.
2. `User.agent` (D2): a unique, optional `OneToOneField` to `agents.Agent`, protected on delete.
   Add the migration and an autocomplete field in the user admin.
3. Tests:
   - the level is saved, read and edited through the reference API;
   - one agent cannot be linked to two users;
   - a user without an agent is allowed.

## 2. Backend: workflow engine and routing

1. New app `apps/validations`, registered in settings and in `tech-stack.md`'s list of apps.
2. Models (D6, D7, D9), all with migrations:
   - `Operation`: kind (the five career kinds of `Evenement`), agent, status, author, the
     `approbation_requise` flag read at submission.
   - `Decision`: operation, step, result, reason, author, time. Never changed or deleted.
   - `RegleApprobation`: kind, unique; `approbation_direction_rh`.
   - A data migration with the initial rules (D9).
3. `validations/circuit.py` (D3 to D5): `validateurs(user, jour)` returns the users who may
   validate an entry of `user` on that day; `approbateurs(user, jour)` returns the directeurs.
   It reads only validated assignments.
4. `validations/services.py` (D7, D8, D10, D11, D17): `soumettre`, `valider`, `rejeter`. Each one:
   - runs in a transaction with `select_for_update`;
   - writes a `Decision`;
   - checks the author rule and the hierarchy;
   - checks pieces through a hook each kind provides.

   Errors are French `ValidationError`s.
5. Tests:
   - **Routing**:
     - attaché → chef de bureau; chef de bureau → chef de service; chef de service → directeur;
     - a vacant chef de bureau sends the entry to the chef de service;
     - two chefs de bureau in one bureau are both validators;
     - a function without a level counts as attaché de bureau;
     - a superior not linked to a user is skipped;
     - a directeur and an agent without an assignment cannot submit.
   - **Transitions**:
     - every allowed transition;
     - every refused transition (validating a draft, submitting a validated operation...);
     - a reason is mandatory, at least 10 characters, on rejection;
     - resubmitting after a rejection.
   - **Approval**: on and off; a directeur who validates also approves in a single decision.
   - **Author rule**: the author cannot decide, even when they are a superior.
   - **Concurrency**: a second decision on the same step is refused.
   - **Audit**: decisions are written to the audit.

## 3. Backend: career events under the workflow

1. `operation` on `Contrat`, `Affectation` and `Classement` (D12). The migration leaves existing
   rows empty.
2. `engager()` creates the Engagement operation in `brouillon` (D13). The admin's add views of
   the three models create or join an operation (D13).
3. **In force means validated** (D14):
   - a `validees()` queryset filter;
   - `contrat_au`, `_au`, `statut_au`, `with_statut`, `date_engagement`, `durees.anciennete_au`
     and the agent list filters (`recherche.py`) use it;
   - `prefetch_evenements` keeps every row but marks the validated ones, so the timeline shows
     pending rows too.
4. `StatutAgent.EN_VALIDATION` (D15) in `statut_au`, `with_statut` and the list filter; mirror it
   in the frontend.
5. **Locks**:
   - `check_rules` refuses changes to rows of a `soumise` or `a_approuver` operation (D16);
   - `joindre` and `retrait` of pieces are refused outside `brouillon` and `rejetee` (D17);
   - the pieces hook for the career kinds reads `etats_pieces()`.
6. Tests:
   - a draft hiring leaves the agent « Engagement à valider »;
   - validating makes the agent active, with seniority;
   - a pending mutation leaves the old unit in force;
   - pending rows still block an overlapping contract;
   - a row added in the admin gets an operation;
   - a row of the Engagement joins the existing operation;
   - existing rows count as validated;
   - locked rows and pieces;
   - list filters on the new status;
   - the number of queries of the list and the detail does not grow.

## 4. Backend: API

1. `validations/views.py` and serializers (D18):
   - list by `boite`, detail with decisions;
   - `soumettre/`, `valider/`, `rejeter/`, `compteur/`;
   - `suivi` for the Direction RH, giving step, service and days waiting.

   Permissions: the `agents` module; the hierarchy and the author rule are checked by the
   services.
2. Events and agent detail carry their operation (D19). `GET /api/auth/me/` returns `agent`.
3. `RegleApprobation` on the reference API, edited by the Direction RH (D9). Add the permissions
   in `roles.py`.
4. Tests:
   - each inbox returns only what it should;
   - each action answers `200`, `400` or `403` as expected;
   - a user who is neither author nor validator gets `403`;
   - `suivi` is refused outside the Direction RH;
   - the counter;
   - the events carry their status;
   - query counts stay fixed.

## 5. Frontend

1. `features/validations/`:
   - API client and types;
   - `ValidationsView.vue` with the tabs À valider, Mes saisies and Suivi (Direction RH only);
   - the confirmation for "Valider" and the reason dialog for "Rejeter" (D20);
   - route `/validations`, `meta.module: 'agents'`.
2. Menu entry "Validations" with the badge from `compteur/`, refreshed after each decision.
3. Agent summary (D21):
   - a status tag and the last rejection reason on each timeline row;
   - "Soumettre" for the author;
   - a header banner while the hiring is not validated.
4. Pièces page: attaching and removing are disabled with an explanation outside `brouillon` and
   `rejetee`. Agent list: the « Engagement à valider » tag and filter.
5. Référentiels: the approval rule per kind of operation, using the generic flat-list screen if
   it fits, otherwise a small table.
6. Tests (Vitest):
   - each tab's rows;
   - validate and reject, with the reason mandatory;
   - badge count and refresh;
   - Suivi hidden outside the Direction RH;
   - timeline tags and the "Soumettre" button shown only to the author on a draft or rejected
     row;
   - pieces disabled when locked;
   - the list status.
7. Check the screens in the light and dark themes and at tablet width.

## 6. Demo data and user guide

1. Demo data:
   - functions get their levels, and an "Attaché de bureau" function is added;
   - a bureau is added under Service Gestion de carrière;
   - HR agents fill each level: an attaché and a chef de bureau in that bureau, the chef de
     service, the directeur of the Direction des Ressources humaines;
   - `demo.carriere`, a new `demo.chef-bureau-carriere`, `demo.chef-carriere` and
     `demo.direction` are linked to them.
2. `docs/user-guide.md`:
   - a new section, "Faire valider une saisie": submit, follow, correct after a rejection;
   - "Valider ou rejeter une saisie";
   - "Suivre les validations" for the Direction RH;
   - the approval parameter;
   - updates to "Engager un agent" and "Consulter la fiche d'un agent".
3. Screenshots through `docs/capture_screenshots.py` (light theme); retake the hiring shots that
   still show the old matricule; rebuild `user-guide.html`.

## 7. Wrap-up

1. Record decisions changed during implementation under "Found during implementation" in
   `requirements.md`.
2. `tech-stack.md`:
   - `apps/validations`;
   - the "in force means validated" rule;
   - `User.agent`;
   - the hierarchy levels.
3. `docs/questions-ouvertes.md`: say under `Q21`, `Q22`, `Q24`, `Q25` and `Q26` that the MVP
   assumption is built.
4. Tick **2.11** in `roadmap.md`; run `/changelog`; run the quality gates.
