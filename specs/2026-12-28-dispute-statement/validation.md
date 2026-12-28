# Dispute statement and amount payable — validation

`feature/dispute-statement` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A line contested whole, admitted at 15 with a reason, counts 15; without a reason, above its amount or below zero it is refused, by the database too | D1 |
| A2 | Correcting the line cancels its decision | D1 |
| A3 | Lines admitted at 40 under a total of 30: 30 to pay, nothing contested; under a total of 50: 40 to pay, 10 contested | D2 |
| A4 | An empty invoice is not submitted; a submitted one refuses every change | D3, D6 |
| A5 | A price list changed after the submission changes no amount; after a rejection it does | D4 |
| A6 | The approval is asked in each case of D5, with its reason, and not for 100 USD without dispute under a threshold of 500 | D5 |
| A7 | The chef validates, then the directeur approves; only the author submits a rejected invoice again | D3, D5 |
| A8 | A validated invoice refuses its cancellation | D6 |
| A9 | A line refused in a validated invoice can be invoiced again without anomaly, and its voucher used; a line paid on a later invoice is « Déjà facturé » on an earlier one | D7 |
| A10 | The statement exists for a validated and contested invoice only; its lines and totals are the invoice's; it names no other patient nor provider | D8 |
| A11 | A statement of 300 lines holds on its pages, with the header on each | D8 |
| A12 | « Validations » shows the amounts to the chef and to the Direction RH, not to Rémunération nor to the Auditeur | D9 |
| A13 | Social decides and submits, the Direction RH gets 403 | D10 |

## 3. Migration, 4. Browser walkthrough

The migrations apply to existing data and to an empty database, twice, and reverse. As Social: decide on a line, submit the
demo invoice; as the chef: validate; as the directeur: approve; as Social: download the statement. A rejection, a correction
and a second submission. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q72` are up to date; **7.8** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.
