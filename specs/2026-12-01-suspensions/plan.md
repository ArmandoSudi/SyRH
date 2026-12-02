# Suspensions — plan

Task groups for roadmap phase 3.4, in this order:

1. the records;
2. the event, the workflow and the API;
3. the effects: status, circuit, post, reader;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the 3.3 code where it fits rather than copying
it: `AvecDecision`, the interim's period checks and exclusion constraint, the career viewset and
dialog patterns.

## 1. Backend: the records

1. `TypeSuspension.evenement` (D2) with its data migration (DISPO → disponibilité, DETA →
   détachement); refused change once used; the reference-data screen shows it.
2. `agents.Suspension` (D1, D3 to D7): fields, both-or-neither decision check, `date_fin >=
   date_debut`, exclusion constraint per agent on `daterange(..., '[]')`, unique `renouvelle`;
   `check_rules` for the type open and its maximum length, the contract, the overlap message, the
   renewal (same type, next day, renewed period validated without reprise, limit), the decision.
3. `agents.Reprise` (D1, D5, D8 to D10): one per period, the latest of its chain, date after its
   first day, decision.
4. `TypeOperation` gains `disponibilite`, `detachement`, `reprise` (needed by the decision rule of
   a saved row).
5. Tests (`test_suspensions.py`, `test_reprises.py`): every rule above, database constraints, rows
   outside the workflow unchecked, audit with author, never deleted.

## 2. Event, workflow and API

1. Data migration adding the three approval rules, off (D11).
2. Opening the operation of the type's kind on create; `piece_exigee` from the type; the Reprise's
   required pieces; both models in `lignes()`.
3. Both models join `MODELES_EVENEMENT`, `prefetch_evenements()`, `evenements_de()` and
   `DETAILS_EVENEMENT` (D12).
4. Admin inlines on the agent page (`fk_name` where needed), a new row opening its operation.
5. Permissions for Gestion de carrière in `roles.py` (D18).
6. `/api/agents/<id>/suspensions/` and `/api/agents/<id>/reprises/` in `carriere_views.py`: list
   (chains with their periods, reprise, "en cours", "reprise attendue"), create, partial update
   while draft or rejected.
7. Tests: workflow (submit without the piece refused, superior validates, author refused), API
   per-field errors, frozen once submitted, access (403 writes for others, readers read, 401),
   timeline details, audit.

## 3. Effects

1. `Agent.suspension_au(jour)` (D13) and `Agent.beneficie_au(jour)` (D17).
2. `StatutAgent.DETACHE`, `EN_DISPONIBILITE` in `statut_au()`, `with_statut()` and the list
   filter (D14); the frontend status list mirrors them.
3. `circuit._titulaires()` and `circuit.poste()` skip a suspended agent (D15).
4. `titulaire_du_poste()` ignores a suspended holder (D16).
5. Tests: status on the first day, during, past the end without reprise, the day of the reprise;
   pending or rejected suspensions change nothing; entries of the suspended chef's bureau go to
   the chef de service and come back after the reprise; a suspended agent cannot submit; a new
   chef can be appointed and an interim shows the post vacant; `beneficie_au`.

## 4. Screens

1. `api/suspensions.ts`; the Carrière card gets a "Positions" list (D19) with "Nouvelle
   suspension", "Renouveler" and "Reprise de service"; `SuspensionDialog.vue` (type, dates
   with the maximum shown, decision) and `RepriseDialog.vue` (date, decision).
2. The summary header and agent list show the new statuses and "Reprise attendue"; the timeline
   describes both events.
3. Vitest tests: list rows and tags, permission gating, button states (in progress, limit
   reached, reprise recorded), dialogs and server errors.
4. Check light and dark themes and phone width.

## 5. Demo data and user guide

1. `create_demo_agents`: one agent en disponibilité already renewed once (limit reached), one
   détaché with the period ended and no reprise (reprise attendue), entered by `demo.carriere`
   and validated; neither in the Direction RH circuit.
2. User guide: "Record a suspension, a renewal and the return to service" and "What a suspension
   changes", with screenshots; rebuild `user-guide.html`.

## 6. Wrap-up

1. Tick 3.4 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
