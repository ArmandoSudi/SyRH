# Training plan and budget — validation

`feature/training-plan` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A need follows the plan: to study, in the draft, in the plan, set aside with a reason and taken back | D1, D2 |
| A2 | A new plan has one line per training asked for, its agents added up, without those set aside | D4 |
| A3 | An empty plan, or a line without a cost, cannot be submitted; a training appears once | D3 |
| A4 | Chef, then Direction RH; rejected, corrected, sent again; an approved version never changes | D5, D6 |
| A5 | A revision copies the approved plan, which stays in force until the new one is approved; one draft at a time | D6, D7 |
| A6 | The follow-up: done, committed, left, outside the plan, sessions without a cost, a cancelled one ignored | D8, D9 |
| A7 | An enrolment in the plan stops at the chef; outside, or without a plan, it goes to the Direction RH with the reason | D11 |
| A8 | The Direction RH approves the enrolments from the session | D12 |
| A9 | Formation and its chef write; the Direction RH and the Auditeur read; the others get 403 | D1 |

## 3. Migration, 4. Browser walkthrough

The migrations apply to existing data and to an empty database, twice, and reverse. As Formation: a need, a revision,
submitted; as the chef, then the Direction RH: approved; the follow-up. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q78` are up to date; **8.5** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 6. Findings

- `peut_decider` in the session was limited to the chef's step: the Direction RH would have had no button there (D12).
- The confirmation of « Validations » named no object for a plan: it now names the year.
- The import of 500 agents went over its 60 s limit once, with a browser and the frontend tests running beside it (74 s);
  alone, its whole file takes 24 s and passes.
