# Exit — plan

Task groups for roadmap phase 3.6, in this order:

1. the record;
2. the event, the workflow and the API;
3. the effects;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the 3.4 code: `AvecDecision`, the event wiring,
the career viewset and dialog patterns, `with_suspension()` / `suspendus()`.

## 1. Backend: the record

1. `agents.Sortie` (D1 to D5): fields, one per agent, both-or-neither decision check; `check_rules`
   for the reason open, the contract, the latest entry, the decision; `piece_exigee` from the
   reason; `TypeOperation.SORTIE`; migrations.
2. Tests (`test_sorties_agent.py`): each rule, rows outside the workflow unchecked, audit, never
   deleted.

## 2. Event, workflow and API

1. Data migration adding the Sortie approval rule, **on** (D13).
2. `Sortie` joins `MODELES_EVENEMENT`, `evenements_de()`, `DETAILS_EVENEMENT`, `lignes()`; admin
   inline; permissions for Gestion de carrière (D14).
3. `/api/agents/<id>/sortie/` (read with the ayants droit for a death, create, correct while draft
   or rejected).
4. Tests: workflow with the approval step, the reason's piece, API errors, access, timeline.

## 3. Effects

1. `Agent.sortie_au(jour)` and an SQL `hors_service(jour)` (suspended or exited); `StatutAgent.SORTI`
   in `statut_au()` and `with_statut()` (D8); the frontend status list.
2. No new entries after the exit (D7): one check called by every event model.
3. Circuit, `titulaire_du_poste()`, `beneficie_au()` and seniority (D9, D10).
4. Sign-in refused (D11): the login view and the session authentication.
5. Ayants droit (D12).
6. Tests for each effect, pending and rejected exits included.

## 4. Screens

1. `api/sortie.ts`; the Carrière card's « Sortie » block and `SortieDialog.vue`; the header « Sorti
   le … »; the timeline; the agent list status.
2. Vitest tests; light and dark themes, phone width.

## 5. Demo data and user guide

1. `create_demo_agents`: one retired agent (validated and approved, exit in the past); demo agents
   kept out of the Direction RH circuit.
2. User guide: « Record an exit (Sortie) » and « What an exit changes », with screenshots; rebuild
   `user-guide.html`.

## 6. Wrap-up

1. Tick 3.6 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
