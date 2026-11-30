# Agent summary page — plan

Task groups for roadmap phase 2.10: age and seniority, the timeline data, the summary page, its
entry points, printing, user guide and wrap-up. Decision numbers (`D1`...) refer to
[`requirements.md`](requirements.md). Each group ends with its tests passing and is committed on
its own. **(asked)**

## 1. Backend: age and seniority

1. `apps/agents/durees.py` (D1 to D3): `age_au(naissance, jour)` and
   `anciennete_au(agent, jour)` returning years, months and days, or `None`; reads the
   prefetched contracts.
2. `AgentDetailSerializer` (D4): `age` and `anciennete` on the context's `aujourdhui`.
3. Tests (`test_durees.py`, `test_api.py`): age the day before, on and after a birthday; a
   29 February birthday in a common and a leap year; seniority on the hiring day (0 0 0), one
   day before (`null`), across a month end and a leap day, with a gap between contracts, after
   the last contract ended, before a future first contract, without contract; the detail carries
   both fields and the list does not.

## 2. Backend: timeline data

1. Check what `GET /api/agents/<id>/evenements/` returns against D6; add the missing fields
   (contract type and dates; unit, function; grade, échelon) to each event, without extra
   queries (`prefetch_evenements`).
2. Tests (`test_evenement_api.py`): each event kind carries its fields; order unchanged; query
   count fixed whatever the number of events.

## 3. Frontend: the summary page

1. `features/agents/api/agents.ts`: types for `age`, `anciennete` and the event fields.
2. `views/AgentSummaryView.vue` with its cards (D7): header, Poste actuel, Identité,
   Coordonnées, Compte bancaire when the user opens `paie` (D8), Chronologie grouping an event's
   rows (D5, D6); a `formatAnciennete` helper ("12 ans 3 mois", "moins d'un mois").
3. Route `/agents/:id(\\d+)` named `agents-fiche`, `meta.module: 'agents'`; "Agent introuvable"
   on `404` (D10).
4. Tests (Vitest): sections filled from the detail; contact details missing; seniority text
   (singular and plural, none); bank card shown and requested only with `paie`; timeline
   grouping, order and pieces state; unknown agent.
5. Check the page in the light and dark themes and at tablet width.

## 4. Frontend: entry points

1. `AgentListView.vue`: rows open `/agents/<id>` (D9); update its tests.
2. Summary "Pièces" button; Pièces page link back to the summary when an agent is chosen.
3. Tests: row click route; both links.

## 5. Printing

1. "Imprimer" button (`window.print()`) and an `@media print` stylesheet (D11): hide shell and
   buttons, force the light tokens, `break-inside: avoid` on cards, footer with the print date
   and the user's name.
2. Test: the button calls `window.print`. Check the print preview in Chrome (A4 portrait) for a
   demo agent with a long timeline.

## 6. User guide

1. `docs/user-guide.md`: "Consulter la fiche d'un agent" under Agents — opening it from the list,
   each card, age and seniority, the timeline and its pieces, printing; who sees the bank
   account. Update "Rechercher un agent" where it says a row opens the Pièces page.
2. Screenshots through `docs/capture_screenshots.py` (light theme); rebuild `user-guide.html`.

## 7. Wrap-up

1. `tech-stack.md`: the `agents/` line names `durees.py` (age and seniority).
2. Run the walkthrough and checks in [`validation.md`](validation.md) on the scratch database.
3. Run all quality gates from [`tech-stack.md`](../tech-stack.md).
4. Record any decision changed on the way under "Found during implementation".
5. Tick **2.10 Agent summary page** in [`roadmap.md`](../roadmap.md).
6. Run `/changelog` on the branch.
