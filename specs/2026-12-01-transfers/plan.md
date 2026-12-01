# Transfers and function changes — plan

Task groups for roadmap phase 3.2, in this order:

1. the record;
2. one holder per post;
3. the event, the workflow and the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the 3.1 code where it fits rather than copying
it: the decision check, the change rules and the history builder.

## 1. Backend: the record

1. `agents.Affectation` (D1): `reference_decision`, `date_decision`, the both-or-neither check
   constraint; migration.
2. Factor the 3.1 rules shared by both histories (decision check, appended at the end, one change
   in progress, `autres()` / `precedent()`) into one helper used by `Classement` and `Affectation`.
3. `Affectation.check_rules` (D2 to D7): same unit and function refused; decision always required
   for a change; dates; `circuit`.
4. Admin: the decision fields on the assignment inline, a form setting `circuit` on new rows,
   `ajuster_type` not needed (one kind).
5. Tests (`test_mutations.py`): each D2 to D7 rule, rows outside the workflow unchecked, the
   database constraint, audit with author; the 3.1 tests still pass after the refactor.

## 2. Backend: one holder per post

1. The holder rule (D8): on the effective date, the other agents' latest assignment (validated or
   pending, not rejected) in the same unit with a function of the same level ≥ 2; French message
   naming the holder and date.
2. Applied to workflow entries (D9): changes and the hiring form (`engagement.py` sets `circuit`).
3. Tests: a second chef de service refused, at hiring and by transfer; allowed once the outgoing
   holder's transfer is recorded (pending or validated); a rejected holder does not count; levels
   1 and none never limited; scripts unchecked.

## 3. Event, workflow and API

1. Opening the Mutation operation (D10); the pieces check refuses submission without the Décision;
   no approval step.
2. `DETAILS_EVENEMENT` gives the decision to the timeline (D15).
3. `/api/agents/<id>/affectations/`: list (history with previous unit and function and the kind
   label of D2), create, partial update, on the 3.1 viewset pattern.
4. Tests: workflow (submit, validate, author refused), in force only once validated and effective
   (D12), the circuit moves pending entries to the new holder (D11), API per-field errors, access
   (Gestion de carrière writes, readers read, 401 anonymous), audit.

## 4. Screens

1. `api/affectations.ts`; the Carrière card gets a "Postes" list and a "Nouvelle affectation"
   button (D14); `AffectationDialog.vue` with the unit tree, the functions open on the date, the
   current post and the decision fields; correction of a draft or rejected row.
2. Mirror the decision in the timeline details.
3. Vitest tests: list rows and labels, permission gating, change in progress, dialog filters and
   server errors.
4. Check light and dark themes and phone width.

## 5. Demo data and user guide

1. `create_demo_agents`: decisions on the existing demo transfers; one transfer entered by
   `demo.carriere` and submitted, waiting for `demo.chef-bureau-carriere`.
2. User guide: "Record a transfer or a function change (Nouvelle affectation)" with screenshots;
   rebuild `user-guide.html`.

## 6. Wrap-up

1. Tick 3.2 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
