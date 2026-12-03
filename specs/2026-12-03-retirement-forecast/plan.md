# Retirement forecast — plan

Task groups for roadmap phase 3.7, in this order:

1. the computation;
2. the API and the export;
3. the screens;
4. demo data and the user guide;
5. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse `durees.carriere_au`, `Parametre.valeur_au`,
`AgentQuerySet.sortis()` and the prefetches of the agent list.

## 1. Backend: the computation

1. `durees.retraite_prevue(agent, jour)` and its `Retraite` result (D1 to D9, D15): age date,
   career date from the reference date, the earliest with its reason, the marks; today's
   parameter values passed in once for a list.
2. Tests (`test_retraite.py`): the earliest of the two and the tie, 29 February (birth and
   hiring), a disponibilité ended and one still running, a détachement, no validated contract,
   validated / pending / future exits, overdue, the 3/6/12 boundaries, a missing parameter.

## 2. API and export

1. `/api/agents/retraites/?horizon=5&unite=&motif=` (D10, D11, D14): overdue, then years with
   their rows; prefetches; a fixed number of queries.
2. `/api/agents/retraites/export/` (D13): the `.xlsx` with openpyxl, same filters and order.
3. The agent detail returns `retraite_prevue` (D12); its query-count test updated.
4. Tests: grouping and order, horizon bounds, filters, access per profile and `401`, the export's
   rows and header, the query count.

## 3. Screens

1. `features/agents`: `api/retraites.ts`, `RetraitesView.vue` at `/agents/retraites` (horizon,
   unit and reason filters, overdue block, year groups with counts, tags, export button), the
   « Retraites » menu entry for the agent readers.
2. The summary line « Retraite prévue le … » with its tag.
3. Vitest tests; light and dark themes, phone width.

## 4. Demo data and user guide

1. `create_demo_agents`: agents reaching 65 within 3 months and 30 years within 12 months, one
   overdue without an exit.
2. User guide: « Prévisions de retraite » with screenshots; rebuild `user-guide.html`.

## 5. Wrap-up

1. Tick 3.7 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
