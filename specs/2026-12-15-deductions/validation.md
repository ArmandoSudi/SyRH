# Deductions — validation

How to know phase 6.8 is done and `feature/deductions` can be merged. All parts must pass: quality
gates, the hand-worked pay cases, automated tests for every acceptance criterion, the access checks,
the migration on existing data and the browser walkthrough **(asked)**.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |

## 2. Worked pay cases **(asked)**

Each case is one automated test that expects these exact figures. The test writes the expected
amounts as they are here; it never computes them.

Grade A: base salary 780, transport 130, housing 260. Grade B: 1 000, 100, 300. CNSS 5 %, union dues
2 %, employer share 13 % (a test value: `Q41` is open). IPR: up to 400, 10 %; up to 800, 12 %; above,
15 %. Unless the case says so: affiliated since 2020, less than one year of seniority, no dependant,
no public holiday. Amounts in USD.

| # | Case | Month | Base | CNSS | IPR | Union | All deductions | Net pay |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| N1 | A, in service all month | Nov. 2026 | 780.00 | 39.00 | 93.60 | 15.60 | 148.20 | 1021.80 |
| N2 | B, in service all month | Nov. 2026 | 1000.00 | 50.00 | 150.00 | 20.00 | 220.00 | 1180.00 |
| N3 | N1, affiliation pending | Nov. 2026 | 780.00 | 0.00 | 93.60 | 15.60 | 109.20 | 1060.80 |
| N4 | N1, 3 days of unjustified absence | Nov. 2026 | 690.00 | 34.50 | 82.80 | 13.80 | 236.10 | 933.90 |
| N5 | N1, unjustified absence all month | Nov. 2026 | 0.00 | 0.00 | 0.00 | 0.00 | 910.00 | 260.00 |
| N6 | A, hired on 15 February 2027 | Feb. 2027 | 420.00 | 21.00 | 50.40 | 8.40 | 79.80 | 550.20 |
| N7 | A, last day 10 November | Nov. 2026 | 270.00 | 13.50 | 27.00 | 5.40 | 45.90 | 359.10 |
| N8 | A, then B from 16 November | Nov. 2026 | 898.46 | 44.92 | 134.77 | 17.97 | 197.66 | 1096.19 |
| N9 | N1, 5 days of sickness | Nov. 2026 | 780.00 | 39.00 | 93.60 | 15.60 | 148.20 | 996.80 |
| N10 | N1, a wife and two children | Nov. 2026 | 780.00 | 39.00 | 93.60 | 15.60 | 148.20 | 1091.80 |
| N11 | N8, 2 days of unjustified absence on 17 and 18 November | Nov. 2026 | 821.54 | 41.08 | 123.23 | 16.43 | 265.36 | 1028.49 |

The employer share is 101.40 in N1 and N3, and 89.70 in N4.

**N12 — The limits of the brackets.** Grade A at another base salary, all month:

| Base | 400.00 | 400.01 | 800.00 | 800.01 |
| --- | --- | --- | --- | --- |
| IPR | 40.00 | 48.00 | 96.00 | 120.00 |

**N13 — The start of the affiliation.** A, affiliated from 1 November: CNSS 39.00 in November. From 2
November: 0.00 in November, 39.00 in December.

**N14 — New values in the month.** N1 with a CNSS rate of 6 % from 16 November: 39.00 in November, 46.80
in December.

N8: gains and benefits 898.46 + 281.54 + 113.85 = 1 293.85. N11: the two days deduct 84.62, of which
1 000 / 26 × 2 = 76.92 of salary.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | N1 to N14 give the figures above. | D3 to D12 |
| B2 | The cases of 6.4 to 6.7 keep their figures. | D12 |
| B3 | A number is refused when it has no digit or a forbidden sign, belongs to another agent, or is the agent's second; a future day or one after the exit is refused. Correcting is audited; deleting is refused. | D1, D2 |
| B4 | An added « Taux × base » deduction is taken, on the base salary or on the gross total, in the order of the items; a closed one is not. | D5, D8 |
| B5 | A missing item, rate or bracket gives a reason. An employer share without a rate stops nobody. | D13 |
| B6 | Net pay = gains + benefits − deductions, and never below zero, over every mix of absence, sickness, hire and exit of the earlier cases. | D12 |
| B7 | The number of queries is the same for 2 agents and for 20. | D16 |
| S1 | « Calcul » shows the deductions, the net pay, the totals and the pending affiliations, and lists them on request. | D14 |
| S2 | The detail shows the number or « affiliation en cours », the base, each rate and amount, and the employer shares apart, with « taux à renseigner » when there is none. | D13, D15 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef read, add and correct the CNSS numbers in their administration page; every other profile is refused. Nobody deletes one. |
| P2 | The audit entries of the numbers are seen by the pay profiles only, as for the bank accounts. |
| P3 | The new figures follow the access of « Calcul ». Reading writes nothing to the database. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the agents, the months, the items and the scales are unchanged.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul »; every total agrees with the sum of the rows.
2. An agent in each IPR bracket, one with an absence and one whose affiliation is pending: each amount
   agrees with a calculation made by hand from the scales.
3. Enter the missing CNSS number: the agent leaves the list of pending affiliations and pays the CNSS.
4. As `demo.direction`: the same figures, with nothing to change.
5. As `demo.auditeur`: `/paie` refused.
6. The table at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
