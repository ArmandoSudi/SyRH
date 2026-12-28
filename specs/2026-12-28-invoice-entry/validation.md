# Invoice entry and import — validation

`feature/invoice-entry` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | The number `f-12 ` is refused when `F-12` exists for the provider, by the database too; accepted for another provider, or once the first is cancelled | D2 |
| A2 | A line without a voucher, without a code, with 2 × 10 = 25 or with a day outside the month is recorded unchanged | D4 |
| A3 | A line without a patient, a day, or any act, or with a quantity of zero is refused beside its field | D4 |
| A4 | The template filled and read again gives the same lines; French decimals and Excel dates are read | D6 |
| A5 | A file with errors is refused whole, every error with its row and column; nothing is saved | D6 |
| A6 | A second import replaces the lines; the earlier ones stay in the database, out of the totals | D6, D7 |
| A7 | A cancelled invoice refuses any change; a cancellation needs a reason; nothing is deleted | D7 |
| A8 | The provider changes while there is no line, and not after | D8 |
| A9 | An import of 500 lines writes one audit entry; a typed line writes its own; the Auditeur sees neither | D9, D10 |
| A10 | Social and its chef write, the Direction RH reads, the others get 403 | D10 |
| A11 | Totals and queries: 5,000 lines are imported in under 5 seconds, a page of lines read in under 0.3 second, with a fixed number of queries | D11 |
| A12 | The demo command changes nothing the second time | D12 |

## 3. Migration, 4. Browser walkthrough

The migration applies to existing data and to an empty database, twice, and reverses. As Social: type an invoice with two
lines, correct one, withdraw one; import the demo file, then a file with errors; cancel an invoice. As the Direction RH:
read, no action. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q70` are up to date; **7.6** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.
