# Exclusions and agent share — validation

`feature/exclusions-agent-share` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A child excluded gets no voucher; the agent and the other children do. The whole family excluded: nobody does | D1, D5 |
| A2 | It counts from its first to its last day, both included, once approved, not before | D2, D3 |
| A3 | A voucher issued before ends the day before; one already issued is « À revoir » | D5 |
| A4 | Only the last day of a validated exclusion changes, and only to come earlier, by the database too | D4 |
| A5 | An overlap is refused; after a rejection the same exclusion is accepted | D6 |
| A6 | Without a rate no share; at 20 %, 40 admitted leave 8, and a rate changed later changes nothing | D7, D8 |
| A7 | A family's lines add up for the agent; a line without a voucher leaves none | D9 |
| A8 | Rémunération reads names and amounts, and nothing of the care; Social gets 403 | D10 |
| A9 | Taken once; removed, it can be taken again; another month does not take it twice | D11 |
| A10 | CDF asks for a rate, and 28 000 CDF at 2 800 are 10 USD | D12 |
| A11 | An agent who left, or with an entry of that deduction, is named and stays to take | D13 |
| A12 | Social enters and ends an exclusion, the Direction RH only reads and approves | D3 |

## 3. Migration, 4. Browser walkthrough

The migrations apply to existing data and to an empty database, twice, and reverse. As Social: exclude a child, see the
voucher refused; as the chef and the directeur: decide; as Social: end it. As Rémunération: take the shares, remove one, take
it again. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md`, `Q12` and `Q73` are up to date; **7.10** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 6. Findings

- A voucher already on another validated invoice is refused by the control, so its line admits nothing and leaves no share.
- Going back before these migrations is refused by the database once an exclusion or a rate exists, as for earlier kinds.
- On a phone the reason of an exclusion was squeezed to a letter by line: its column now keeps a width and the list scrolls.
