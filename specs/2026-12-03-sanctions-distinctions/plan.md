# Sanctions and distinctions — plan

Task groups for roadmap phase 3.8, in this order:

1. the reference tables;
2. the records;
3. the workflow, the events and the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the 3.4 code: `TypeSuspension` and its
Référentiels tab, `AvecDecision`, the event wiring, the career viewset and dialog patterns.

## 1. Reference tables

1. `TypeSanction` (with `retenue`, `datee`) and `TypeDistinction` (with `montant`), document
   type, dates, flags fixed once used (D1, D2, D6); migrations; admin; edit permissions in the
   roles matrix.
2. `create_demo_sanctions` with the demo lists (D3).
3. The « Sanctions et distinctions » tab in Référentiels (list, add, edit, close).
4. Tests: rules, permissions, the tab.

## 2. Records

1. `agents.Sanction` and `agents.Distinction` (D4 to D9, D11): fields following the type, dates,
   decision, `piece_exigee`, never deleted, `check_apres_sortie`; migrations.
2. Tests (`test_sanctions.py`): each rule, rows outside the workflow unchecked, audit.

## 3. Workflow, events and API

1. `TypeOperation.SANCTION` / `DISTINCTION`; data migration for the approval rules (D12).
2. Both join `MODELES_EVENEMENT`, `DETAILS_EVENEMENT`, `lignes()`; admin inlines; the
   permission `agents.view_sanctions` (D14) and its holders.
3. `/api/agents/<id>/sanctions/` and `/api/agents/<id>/distinctions/` (list, create, correct);
   sanctions left out of the timeline and event pieces for those without the permission.
4. Tests: workflow with and without approval, pieces, API errors, access per profile, timeline.

## 4. Screens

1. `api/sanctions.ts`, the Carrière card « Sanctions et distinctions » list, `SanctionDialog.vue`
   and `DistinctionDialog.vue` (fields by type), the timeline (D15).
2. Vitest tests; light and dark themes, phone width.

## 5. Demo data and user guide

1. `create_demo_agents`: a validated blâme, a retenue sur traitement waiting for the Direction
   RH's approval, a validated distinction.
2. User guide: « Record a sanction or a distinction », the Référentiels tab, with screenshots;
   rebuild `user-guide.html`.

## 6. Wrap-up

1. Tick 3.8 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main`, then pushing and the Milestone 3 pull request,
   stay the user's call. **(asked)**
