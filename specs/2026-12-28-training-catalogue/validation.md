# Training catalogue and providers — validation

`feature/training-catalogue` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A training needs a title and a field; its length is between 1 and 5,000 hours or empty | D1 |
| A2 | « informatique » is saved as « Informatique » when that field exists | D2 |
| A3 | A title, or an organisation in the same town, entered twice in other capitals is refused, by the database too | D4 |
| A4 | Taken out, a row stays in the list, marked, and comes back; nothing is ever deleted | D5 |
| A5 | Formation and its chef write; the Direction RH reads; the other profiles get 403 | D6 |
| A6 | Every write is in the audit log under Formation | D5 |

## 3. Migration, 4. Browser walkthrough

The migration applies to existing data and to an empty database, twice, and reverses. As Formation: add a training and an
organisation, correct one, take it out and back; as the Direction RH: read. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [ ] Parts 1 to 4 pass, nothing out of scope slipped in.
- [ ] User guide, role matrix, `tech-stack.md` and `Q74` are up to date; **8.1** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
