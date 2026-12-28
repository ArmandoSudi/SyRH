# Voucher lifecycle — validation

`feature/voucher-lifecycle` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

Each has at least one automated test. A voucher issued on 10/03/2026 is valid until 08/04/2026.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | On 08/04 the voucher is « Émis », on 09/04 « Expiré », with nothing written in between | D1 |
| A2 | Marked used on 20/03, it stays « Utilisé » after 09/04; cancelled, it stays « Annulé » | D1 |
| A3 | A validated emergency is « Utilisé »; a waiting or rejected one has no status | D2 |
| A4 | The day of the care is refused before 10/03, after 08/04 and after today | D4 |
| A5 | A second mark is refused, by the database too, also in two simultaneous transactions | D4 |
| A6 | A withdrawn mark gives back the former status; the voucher can be marked again; the row stays | D5 |
| A7 | A cancellation without a reason, of a used voucher or of a cancelled one is refused | D6 |
| A8 | Neither event can be changed otherwise or deleted | D5, D6 |
| A9 | A validated emergency is cancelled by the chef, refused to Social; a waiting one is refused to both | D7 |
| A10 | A cancelled voucher is not printed; a used and an expired one are | D8 |
| A11 | The check of a cancelled, used or expired voucher says so | D9 |
| A12 | An agent exited or suspended, a dependant or an agreement ended after the issue: the voucher is listed with the reason; a used or cancelled one is not | D10 |
| A13 | The alert opens 3 days before the last day, resolves when the voucher is used or cancelled, and names no care | D11 |
| A14 | The filter by status and the statuses shown agree; the queries do not grow with the vouchers | D1, D14 |
| A15 | Social and its chef write, the Direction RH reads, the others get 403, nobody signed in 401 | D12 |
| A16 | The audit log shows the events to the Direction RH, not to the Auditeur | D13 |
| A17 | The demo command changes nothing the second time | D15 |

## 3. Migration on existing data

On a database of 7.4: no voucher changes, none is used or cancelled. It reverses, and applies to an empty database.

## 4. Browser walkthrough

As Social: mark a voucher used, withdraw the mark, cancel it, check its code; filter by status; open the vouchers to
review. As the Direction RH: read all of it, no action. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass.
- [x] Nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q68` are up to date; **7.5** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.
