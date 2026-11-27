# Children — plan

Task groups for roadmap phase 2.13, in this order:

1. the record;
2. the event and the workflow;
3. the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. **(asked)**

## 1. Backend: the record

1. `agents.Enfant` (D1): fields, `module = "agents"`, `NO_DELETE`, ordering by agent and birth,
   `__str__`, the `operation` foreign key; database checks on the name, place and the 1900 limit.
2. `check_rules` (D2 to D5): a child recorded once across agents, dates, the age limit, agent
   fixed, frozen while its operation is submitted (`check_operation_libre`); `normalise` trims
   the names.
3. Migration; admin page (read and correct only, as 2.12 D15) and an inline on the agent page with
   the validation column.
4. Tests:
   - creation and label, for a male and a female agent; several children for one agent;
   - the same child under the same or another agent is refused, ignoring case and spaces;
   - each date rule; the age limit, and no check without the parameter;
   - the agent cannot change; never deleted; audited with its author.

## 2. Backend: event and workflow

1. `TypeOperation.NAISSANCE` (D6), mirrored in the frontend list; a data migration adds the
   Naissance approval rule, off (D9).
2. `Enfant` in `MODELES_EVENEMENT`, `evenements_de()`, `prefetch_evenements()` and the pieces
   check's `lignes`, with `evenement` and `date_evenement`; `DETAILS_EVENEMENT` gives its fields
   to the timeline.
3. Creating a child opens its operation (D8), from the API and the admin inline;
   `Agent.enfants_valides()` (D10).
4. Tests:
   - the event kind, date and label; the pieces state;
   - submission refused without the certificate, accepted with it; frozen once submitted;
   - routed to the author's superior; no approval step by default;
   - `enfants_valides()` only returns validated children;
   - query counts of the events and the detail stay fixed with several children.

## 3. Backend: API

1. `POST /api/agents/<id>/enfants/` and `PATCH /api/agents/<id>/enfants/<pk>/` (D12), French
   errors on their fields; `PATCH` refused unless the operation is `brouillon` or `rejetee`.
2. `enfants` in the agent detail, with their operations, prefetched.
3. Permissions in `roles.py` (D11).
4. Tests:
   - who may add and correct; others get `403`;
   - a duplicate child, bad dates, a child over the age limit answer `400` on their fields;
   - correcting a submitted child answers `400`; a rejected one can be corrected and resubmitted;
   - the detail carries the children for every Agents reader.

## 4. Frontend

1. Types and API calls for children; `NAISSANCE` in the operation list.
2. `EnfantDialog.vue`: add and correct, French errors under each field.
3. The Dépendants card (D13): the children under the wife with sex, date of birth, age and status;
   **Ajouter un enfant**, **Corriger**; Naissance on the timeline with **Soumettre**.
4. Tests (Vitest):
   - the card with a wife and children, with children only, empty;
   - **Ajouter un enfant** for a female agent too, hidden without the permission;
   - the dialog sends the fields and shows the errors;
   - **Corriger** only on a draft or rejected child;
   - the age shown;
   - Naissance on the timeline.
5. Check the summary in the light and dark themes and at tablet width.

## 5. Demo data and user guide

1. Demo data: validated children with their birth certificates for `ARPTC/0001/2008` and for a
   female demo agent.
2. `docs/user-guide.md`: "Enregistrer un enfant" (the card, the form, the certificate,
   submission) and the children in the Dépendants card of "Consulter la fiche d'un agent".
3. Screenshots through `docs/capture_screenshots.py` (light theme) on the scratch servers; rebuild
   `user-guide.html`.

## 6. Wrap-up

1. Record decisions changed during implementation under "Found during implementation" in
   `requirements.md`.
2. `tech-stack.md`: children as dependants under the workflow.
3. Tick **2.13** in `roadmap.md`; run `/changelog`; run the quality gates.
