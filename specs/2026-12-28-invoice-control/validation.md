# Invoice control — validation

`feature/invoice-control` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

The voucher is valid from 10/03 to 08/04/2026 at the hospital, where act C001 costs 20 USD.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A line that agrees has no anomaly; 1 × 18 USD neither | D3, D5 |
| A2 | Each anomaly of D3 is found alone, with its reason and the amount contested | D3, D6 |
| A3 | 2 × 25 written 60 has two anomalies and contests 20 | D3, D6 |
| A4 | 2 × 20 written 30 is reported and contests 0 | D6 |
| A5 | « jean KABONGO », without accent, is recognised; « Jean » alone and another name are not | D4 |
| A6 | Two lines on one voucher agree; the same act and day twice contests the second | D8 |
| A7 | A voucher on two invoices is contested on the later one only; not once the earlier is cancelled, or its line withdrawn | D3 |
| A8 | The price is the one of the day of the care when the price list changes within the month | D3 |
| A9 | A total of 50 for lines of 40 contests 10 more; a total of 30 is reported and contests nothing | D7 |
| A10 | The voucher becomes « Facturé », in the lists and the filter; neither used nor cancelled any more; free again once the line is withdrawn | D9 |
| A11 | `LecteurDePrix` and `prix_au` give the same prices | D12 |
| A12 | 5,000 lines are controlled in under 2 seconds, with a fixed number of queries | D1 |
| A13 | The Excel statement has every line in anomaly and the totals; the Direction RH reads, others get 403 | D10, D11 |

## 3. Migration, 4. Browser walkthrough

The migration applies to existing data and to an empty database, twice, and reverses. As Social, on the demo invoice: read
the control, choose an anomaly, download the statement, correct a line and see it leave. As the Direction RH: read. At 1280
and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q71` are up to date; **7.7** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.
