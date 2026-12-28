# List builder and exports — requirements

Roadmap phase **9.2 List builder and exports**: any list of the staff, with the columns, filters and sorts one chooses, saved,
and exported in PDF or Excel.

Branch: `feature/list-builder`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `TRA-06` (« fournir les rapports standard de chaque module, exportables en PDF et Excel ») and
  `TRA-07` (« un générateur de listes : choix des colonnes, filtres, tris, sauvegarde du modèle »).
- **Already in place**: the exports of each module: retirements, attendance statement, registers and returns of the pay, medical
  consumption, training statistics. They stay where they are.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — Five sources**: agents, on a day; dependants, on a day; career events, absences and trainings, over a period.
- **D2 — No pay, no care, no sanction** **(recommended)**: those lists stay in Paie, Social and Carrière, with their own rights.
  A list says nothing its reader cannot already open.
- **D3 — The contact details** are columns only for who may read them. Using one in a filter or a sort needs the same right.
- **D4 — Validated data only**, read on the day of the row: the service of an absence is the agent's that day.
- **D5 — Filters** by the nature of the column: a text contains, a choice among the values present or all but them, a date or a
  number between two bounds; empty, not empty. All of them apply together. Three sorts at most.
- **D6 — Shown first**: the first 100 rows and the total, before any export.
- **D7 — Excel** has every row, dates and numbers being real ones. **PDF** is in landscape, twelve columns at most, with the title,
  the date, the filters and the number of rows.
- **D8 — Saving** keeps the source, columns, filters and sorts, not the dates. A saved list is its author's; they may share it.
  Only they change it or take it out. One that uses a column its reader has no right to is not shown to them.
- **D9 — Standard lists** come with SyRH: staff in service, contracts coming to an end, dependent children, exits, career events,
  absences, trainings followed. They are a starting point, never changed.
- **D10 — Who** **(recommended)**: every profile that opens Agents.

Out of scope: groups with subtotals (the dashboard, 9.3, gives the splits); sending a list by email on a schedule.

## Open points

`Q80`, a new question: which standard reports does each service send today, and in which form? The merge does not wait for it.
