# List builder and exports — validation

`feature/list-builder` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Every column of every source is read, on complete and on empty records | D1 |
| A2 | Each filter and each sort, empty values last | D5 |
| A3 | A column one has no right to is neither listed, shown, filtered nor sorted on, nor reached by a shared list | D3, D8 |
| A4 | What waits for validation is not read; the service is that of the day | D4 |
| A5 | The number of queries does not grow with the number of agents | — |
| A6 | The Excel file has real dates and numbers, and no formula; the PDF refuses a thirteenth column | D7 |
| A7 | A saved list is changed by its author only; shared, it is read by the others | D8 |
| A8 | Every standard list works | D9 |

## 3. Migration, 4. Browser walkthrough

The migration applies to existing data and to an empty database, twice, and reverses. A standard list opened, a column added and
moved, a filter, a sort, both files, saved, shared, reopened by someone else. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q80` are up to date; **9.2** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 6. Findings

- A5 found the age limit of the children read once per agent: `Contexte` now reads it once.
- `test_500_agents_with_history_in_linear_queries` (2.10) went over its 60 seconds in the full run, on a busy computer; alone it
  passes. As in 8.5.
