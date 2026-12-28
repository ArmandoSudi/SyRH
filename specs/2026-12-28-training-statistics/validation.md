# Training statistics — validation

`feature/training-statistics` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Only the validated enrolments of the sessions over in the year count; a cancelled session, one to come, do not | D1 |
| A2 | An absent agent is not trained and bears a cost; one whose attendance is missing is counted apart | D2, D4 |
| A3 | The hours are those followed; the costs of a reading add up to the total | D3, D4 |
| A4 | The unit and category are those of the first day; a bureau counts in its service | D5 |
| A5 | An agent trained twice counts once; the share trained counts the agents in service | D6, D8 |
| A6 | The Excel has the same figures and one row per enrolment | D7 |
| A7 | Only who opens Formation reads | D7 |

## 3. Browser walkthrough

The four readings, another year, the file, at 1280 and 390 px, both themes, no console error.

## 4. Definition of done

- [x] Parts 1 to 3 pass, nothing out of scope slipped in.
- [x] User guide, role matrix and `tech-stack.md` are up to date; **8.6** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 5. Findings

- The tiles and the columns of numbers of « Plan et budget » moved to `shared/forms/listes.css`; the writing of an Excel row
  moved from the medical consumption to `core/classeurs.py`.
