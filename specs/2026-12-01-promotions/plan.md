# Promotions — plan

Task groups for roadmap phase 3.1, in this order:

1. the record;
2. the event and the workflow;
3. the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. Backend: the record

1. `agents.Classement` (D1): add `reference_decision` and `date_decision`, with French labels and
   help texts; a check constraint that both are given or neither (D4); migration.
2. A ranking helper for échelons (D3): `(catégorie rang, grade rang, échelon numéro)`, in one place
   used by the rule and the frontend payload.
3. `Classement.check_rules` (D3 to D7), with French messages per field:
   - the previous row (latest before the effective date, validated or pending) must rank lower;
   - a promotion with an operation requires the decision; one decision field requires the other;
   - the decision date is not in the future;
   - a new change is dated after the agent's latest row;
   - no new change while another is draft, submitted or awaiting approval.
4. Admin: the two fields on the classification admin and the agent inline.
5. Tests (`test_classements.py`):
   - decision fields saved and audited with their author;
   - each D3 case: higher catégorie, higher grade, higher échelon accepted; equal and lower refused;
     hiring and imported rows not checked;
   - D4: promotion without decision refused; advancement without decision accepted; one field
     without the other refused, by the model and the database;
   - D5: retroactive and future effective dates accepted; future decision date refused;
   - D6 and D7 refusals; a rejected change does not block.

## 2. Backend: event and workflow

1. Creating a classification change opens its operation with the type of its computed kind (D8),
   from the API and the admin; correcting a modifiable row updates the type.
2. Check that the existing approval rules give D9 and that the 2.7 pieces check refuses a promotion
   without its Décision (D10); no new migration expected.
3. `DETAILS_EVENEMENT` gives the decision to the timeline (D15).
4. Tests:
   - a promotion opens a `promotion` operation, an advancement an `avancement` one; changing the
     grade of a draft switches the type;
   - submitting a promotion without the Décision is refused; with it, it goes to `a_approuver`;
     an advancement goes straight to the superior;
   - D11: `classement_au()` returns the old classification before validation and before the
     effective date, the new one from the effective date once validated; the list and summary
     follow.

## 3. API

1. A classification endpoint under the agent (`/api/agents/{id}/classements/`): list, create,
   partial update, following the `DependantViewSet` pattern, with `AuthorMixin` and
   `BaseModelSerializer`.
2. The serializer returns, per row, the previous classification (old grade), the computed kind,
   the decision, the operation id and status; it refuses writes on a frozen row (D13).
3. Permissions (D12): Gestion de carrière writes; every profile reading the agent record reads.
4. Tests (`test_api.py`, `test_access.py`): create and correct per field errors in French; 403
   for other profiles on writes; the author cannot validate; audit readers see the entries.

## 4. Screens

1. `features/agents/api/classements.ts`: typed list, create, update.
2. `ClassementDialog.vue` (D14): current classification shown; catégorie, grade and échelon pickers
   filtered to what is open on the effective date and ranks above the current one; effective
   date, decision reference and date (required when the grade changes); per-field errors.
3. A Carrière card on `AgentSummaryView.vue`: history newest first with old → new, kind,
   dates, decision and status tag; the button and the edit action shown by permission.
4. Mirror the decision in `EvenementsPanel.vue` details.
5. Vitest tests: the dialog's filters and required fields, the card's rows and permission gating.
6. Check both themes and a narrow width in the browser.

## 5. Demo data and user guide

1. `create_demo_agents`: two validated promotions (one retroactive), one validated échelon
   advancement, and one promotion submitted and awaiting approval, with their decisions and
   attached Décision documents.
2. `docs/user-guide.md`: a Gestion de carrière section, "Enregistrer une promotion ou un
   avancement d'échelon", with screenshots; rebuild `user-guide.html`.

## 6. Wrap-up

1. Tick 3.1 in [`roadmap.md`](../roadmap.md).
2. Update [`tech-stack.md`](../tech-stack.md): the decision on `Classement`, the upward rule, the
   classification endpoint.
3. Record findings and any open point in `requirements.md`.
4. Run the changelog skill; merge `feature/promotions` into `main` locally once
   [`validation.md`](validation.md) passes.
