# Wife — plan

Task groups for roadmap phase 2.12, in this order:

1. the record;
2. the event and the workflow;
3. the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. **(asked)**

## 1. Backend: the record

1. `agents.Conjoint` (D1, D4): fields, `module = "agents"`, `NO_DELETE`, ordering, `__str__`,
   the `operation` foreign key (2.11 D12); a unique constraint on the agent (D3) with a French
   message.
2. `check_rules` (D2, D4): refused for a female agent, dates, agent fixed, frozen while its
   operation is submitted (`check_operation_libre`); `normalise` trims the names.
3. Migration; admin page (read-only agent once saved, no delete) and an inline on the agent page
   with the validation column.
4. Tests:
   - creation and label;
   - a female agent is refused; a second wife is refused, by the model and by the database;
   - each date rule; the agent cannot change; never deleted;
   - audited with its author.

## 2. Backend: event and workflow

1. `Evenement.MARIAGE` and `TypeOperation.MARIAGE` (D5), mirrored in the frontend lists; a data
   migration adds the Mariage approval rule, off (D8).
2. `Conjoint` in `MODELES_EVENEMENT`, `evenements_de()` and `prefetch_evenements()`, with
   `evenement` and `date_evenement`; `DETAILS_EVENEMENT` gives its fields to the timeline.
3. The reference data: the Acte de mariage document type and its requirement for Mariage, in the
   demo commands (D6).
4. Creating a wife opens its operation (D7), from the API and the admin; the pieces check of
   `apps/agents/validation.py` covers it; `Agent.conjoint_valide()` reads a validated wife.
5. Tests:
   - the event kind, date and label; the pieces state;
   - submission refused without the certificate, accepted with it; frozen once submitted;
   - routed to the author's superior; no approval step by default;
   - query counts of the events and the detail stay fixed.

## 3. Backend: API

1. `POST /api/agents/<id>/conjoint/` and `PATCH /api/agents/<id>/conjoint/<pk>/` (D10), French
   errors on their fields; `PATCH` refused unless the operation is `brouillon` or `rejetee`.
2. `conjoint` in the agent detail, with its operation (D10).
3. Permissions in `roles.py` (D9).
4. Tests:
   - who may add and correct; others get `403`;
   - a female agent, a second wife, bad dates answer `400` on their fields;
   - correcting a submitted wife answers `400`; a rejected one can be corrected and resubmitted;
   - the detail carries the wife for every Agents reader.

## 4. Frontend

1. Types and API calls for the wife; `MARIAGE` in the event and operation lists.
2. `ConjointDialog.vue`: add and correct, French errors under each field.
3. The **Dépendants** card on the agent summary (D11): the wife and her status, **Ajouter
   l'épouse**, **Corriger**; Mariage on the timeline with **Soumettre**.
4. Tests (Vitest):
   - the card with and without a wife;
   - the button hidden for a female agent, when a wife exists, and without the permission;
   - the dialog sends the fields and shows the errors;
   - **Corriger** only on a draft or rejected wife;
   - Mariage on the timeline.
5. Check the summary in the light and dark themes and at tablet width.

## 5. Demo data and user guide

1. Demo data:
   - the Acte de mariage type and requirement;
   - a married demo agent with a validated wife;
   - `demo.personnel` and `demo.chef-personnel` linked to agents of Service Administration du
     personnel, so that the circuit works.
2. `docs/user-guide.md`: "Enregistrer l'épouse d'un agent" (the card, the form, the certificate,
   submission) and the Dépendants card in "Consulter la fiche d'un agent".
3. Screenshots through `docs/capture_screenshots.py` (light theme) on the scratch servers; rebuild
   `user-guide.html`.

## 6. Wrap-up

1. Record decisions changed during implementation under "Found during implementation" in
   `requirements.md`.
2. `tech-stack.md`: dependants as event records under the workflow.
3. Tick **2.12** in `roadmap.md`; run `/changelog`; run the quality gates.
