# Dashboard — validation

`feature/dashboard` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | The headcount is that of the list of agents; each split adds up to it | D2, D3 |
| A2 | An agent leaving for two reasons is counted once, on the earlier date | D4 |
| A3 | The payroll mass is the cost of the month's recapitulation (6.17); a month not closed is absent | D5 |
| A4 | The absenteeism is the rate of the attendance report; the spend is the total of the consumption | D6, D7 |
| A5 | Each block answers 403 without its right, and the page does not ask for it | D1 |
| A6 | The number of queries does not grow with the number of agents | — |

## 3. Browser walkthrough

Each figure compared with the page it comes from. At 1280 and 390 px, both themes, no console error. A block that fails leaves the
others.

## 4. Definition of done

- [ ] Parts 1 to 3 pass, nothing out of scope slipped in.
- [ ] User guide, role matrix, `tech-stack.md` and `Q81` are up to date; **9.3** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
