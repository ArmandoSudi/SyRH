# Hospitals and providers — validation

How to know phase 7.1 is done and `feature/hospitals-providers` can be merged. All parts must pass **(asked)**: quality
gates, automated tests for every criterion, the access checks, the migration on existing data and the browser
walkthrough. No volume check: the list will hold a few dozen rows.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL. Each database constraint is also
tested without going through the model's own checks.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A provider needs a type, a code, a name and a town; an unknown type is refused | D1, D2 |
| A2 | The code is saved in capitals; a second provider with the same one is refused, even if the first has no agreement left | D3 |
| A3 | The same name, type and town is refused, whatever the capitals and spaces; accepted in another town or type | D4 |
| A4 | A wrong phone or email is refused beside its field; the agents' contact details behave as before | D6 |
| A5 | An agreement covers its first and its last day, not the day after; without an end it covers every later day | D7, D8 |
| A6 | An end before the start is refused; one day is accepted | D7 |
| A7 | Two agreements of one provider that share a day are refused; the next day is accepted; two providers do not affect each other | D9 |
| A8 | A renewal while the current agreement has no end is refused, with what to do | D9 |
| A9 | The four states are right on the day before, the first day, the last day and the day after | D11 |
| A10 | An agreement cannot change provider; a deletion answers 405, and no delete permission exists | D10 |
| A11 | A provider and its first agreement are saved together; if the agreement is refused, no provider is left | D19 |
| A12 | Creations and corrections are in the audit log under Social, with their author; the Direction RH reads them, the Auditeur does not | D14 |
| A13 | The number of queries of the list does not grow with the providers | D15 |
| A14 | The list filters by type, state and text; its empty and error states show | D17 |
| A15 | The demo command is refused without `DEBUG`, gives the four types and states, and changes nothing the second time | D20 |

## 3. Access checks

| Profile | Read | Add, correct |
| --- | --- | --- |
| Social | Yes | Yes |
| Chef de service — Social | Yes | Yes |
| Direction RH | Yes | 403 |
| Auditeur, Administrateur système, other profiles, an account without a profile | 403 | 403 |
| Not signed in | 401 | 401 |

## 4. Migration on existing data

Demo data made by `main`, then `migrate` on the branch: the existing rows are unchanged, the list is empty, and the
profiles have their new permissions. The migration also applies to an empty database and reverses. A second
`migrate` changes nothing.

## 5. Browser walkthrough

1. As Social: open « Social », filter by type, state and text; open a card.
2. Add a provider with its first agreement, first with errors (code taken, wrong phone, end before start), then right.
3. Correct its phone; try a renewal that overlaps, then a right one; end an agreement early.
4. As the Direction RH: the list and a card, no button; the entries in the audit log.
5. As the Auditeur and as Rémunération: no « Social » menu, and the address typed by hand is refused.
6. At 1280 and 390 px, in both themes, with no error in the console.

## 6. Definition of done

- [ ] Parts 1 to 5 pass.
- [ ] Nothing out of scope slipped in: no price list, voucher, bank account, scanned agreement or alert.
- [ ] The decisions changed on the way are under « Findings » in `requirements.md`.
- [ ] User guide, `Q13`, role matrix and `tech-stack.md` are up to date; **7.1** is ticked in the roadmap.
- [ ] The changelog has been updated on the branch.
