# Training and absences — validation

`feature/training-absences` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | An unpaid absence from Monday to Friday, with a training on Tuesday and Wednesday: 3 days for pay, not 5 | D2 |
| A2 | The days come back when the session is cancelled, the agent withdrawn or marked absent | D1 |
| A3 | A month already sent to pay gets a correction | D2 |
| A4 | The attendance report: expected = present + absent + in training; sickness wins; the rate leaves training out | D3, D5 |
| A5 | Unpaid absence and annual leave refused on a day of training, by name; sickness accepted | D3 |
| A6 | An agent on leave is refused for a session to come, at entry and at validation; accepted for a past one | D4 |
| A7 | A session whose agent left since can still have its cost corrected | D8 |
| A8 | The list shows the running and coming trainings, to readers of Agents only | D6 |

## 3. Browser walkthrough

As Administration du personnel: the list, an absence refused; the attendance report and its Excel file. At 1280 and 390 px,
both themes, no console error. No migration in this phase.

## 4. Definition of done

- [x] Parts 1 to 3 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q77` are up to date; **8.4** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 5. Findings

- Correcting the cost of a session checked its agents again, and failed once one of them had left. Only new dates do now (D8).
- The payroll control reads the absences directly from the files for the current month: it now leaves the training out too.
