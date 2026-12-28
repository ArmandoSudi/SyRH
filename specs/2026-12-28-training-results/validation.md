# Results and certificates — validation

`feature/training-results` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Refused before the end of the session, or for an enrolment not validated or withdrawn | D1 |
| A2 | A partial attendance needs hours below the session's; an absent agent has no hours and no result; by the database too | D2, D3 |
| A3 | One wrong line refuses all, and the refusal names the agent | D4 |
| A4 | The certificate is in the agent's documents; a new file retires the old one; an absent agent has none | D5 |
| A5 | Without a type of document for « Formation », the refusal says what to set | D5 |
| A6 | With results: no cancellation, no withdrawal, no future dates, no length below the hours followed | D6 |
| A7 | The record shows validated trainings only, and the skills of those followed and not failed | D7, D8 |
| A8 | Gestion de carrière reads the record's card; it writes nothing | D7 |

## 3. Migration, 4. Browser walkthrough

The migration applies to existing data and to an empty database, twice, and reverses. As Formation: results of a session, a
certificate, its replacement; as Gestion de carrière: the record. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [ ] Parts 1 to 4 pass, nothing out of scope slipped in.
- [ ] User guide, role matrix, `tech-stack.md` and `Q76` are up to date; **8.3** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
