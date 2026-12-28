# Sessions and participants — validation

`feature/training-sessions` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Training, organisation, place, dates and length are required; a cost in CDF needs its rate, by the database too | D1, D3 |
| A2 | Yesterday's session is « Terminée », today's « En cours », tomorrow's « Prévue » | D4 |
| A3 | Several agents are enrolled together or not at all, and the refusal names the agent | D6, D7 |
| A4 | Refused: not in service, already enrolled, on another session the same days, no place left | D7 |
| A5 | The chef validates all at once; an author never validates their own | D6 |
| A6 | A rejected or withdrawn agent frees the place and can be enrolled again; the old row stays | D8, D9 |
| A7 | New dates that an enrolled agent cannot follow are refused | D5 |
| A8 | A cancelled session takes no change and no agent, and what waited cannot be validated | D5 |
| A9 | Formation and its chef write; the Direction RH and the Auditeur read; the others get 403 | D6 |

## 3. Migration, 4. Browser walkthrough

The migrations apply to existing data and to an empty database, twice, and reverse. As Formation: a session, two agents; as
the chef: validate; as Formation: withdraw one, cancel a session. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q75` are up to date; **8.2** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 6. Findings

- `Q(taux__range=…)` alone let a cost in CDF without its rate through: a `CHECK` accepts what is unknown. The constraint also
  says the rate is not null.
- Counting the participants dropped the model's order: the list now asks for it.
- The migration of the kind of operation is not undone on data that has enrolments, as for the kinds before it.
