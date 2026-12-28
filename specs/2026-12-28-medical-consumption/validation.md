# Medical consumption reports — validation

`feature/medical-consumption` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | An invoice counts once validated, not before, and for the amount admitted | D1 |
| A2 | The months of the invoices bound the period, both included | D2 |
| A3 | The four readings of the same invoices give the same total, in each currency | D3 |
| A4 | The agent's row is the sum of the rows of their beneficiaries | D4 |
| A5 | A line without a voucher, admitted by decision, is « Sans bon rattaché » | D5 |
| A6 | Lines admitted at 40 under a total of 30: 40 for the agent, a reduction of 10, 30 for the provider and the month | D6 |
| A7 | The Excel file has the rows of the screen, and the acts add up to the same total | D7 |
| A8 | Rémunération and the Auditeur get 403 | D8 |
| A9 | 5 000 lines are read in less than 2 seconds, in a fixed number of queries | — |

## 3. Browser walkthrough

As Social: the four readings, an agent opened, a period without care, the Excel file. As the Direction RH: the same. At 1280
and 390 px, both themes, no console error. No migration in this phase.

## 4. Definition of done

- [ ] Parts 1 to 3 pass, nothing out of scope slipped in.
- [ ] User guide, role matrix and `tech-stack.md` are up to date; **7.9** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
