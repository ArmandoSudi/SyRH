# Base salary and prestation — validation

How to know phase 6.4 is done and `feature/base-salary` can be merged. All parts must pass: quality
gates, the hand-worked pay cases, automated tests for every acceptance criterion, the access
checks, the migration on existing data and the browser walkthrough **(asked)**.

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

Two grades. A: base salary 780, transport 130, so 30 and 5 a day, 35 together. B: base salary 1 000,
transport 100, so 1 100 / 26 a day. No public holiday unless the case says so. Amounts in USD.

| # | Case | Counted days | Days due | Days of absence | Base salary | Transport | Deduction | Prestation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | A, November 2026, in service all month | 25 | 26 | 0 | 780.00 | 130.00 | 0.00 | 910.00 |
| C2 | C1, absent 3 to 5 November | 25 | 26 | 3 | 780.00 | 130.00 | 105.00 | 805.00 |
| C3 | B, November 2026, absent on the 3rd | 25 | 26 | 1 | 1000.00 | 100.00 | 42.31 | 1057.69 |
| C4 | A, absent all November | 25 | 26 | 26 | 780.00 | 130.00 | 910.00 | 0.00 |
| C5 | A, hired on 15 February 2027 (12 days out of 24 in service) | 24 | 14 | 0 | 420.00 | 70.00 | 0.00 | 490.00 |
| C6 | A, last day of service 10 November 2026 | 25 | 9 | 0 | 270.00 | 45.00 | 0.00 | 315.00 |
| C7 | A, suspended from 16 November 2026 | 25 | 13 | 0 | 390.00 | 65.00 | 0.00 | 455.00 |
| C8 | A, then B from 16 November 2026 (12 days, then 14) | 25 | 26 | 0 | 898.46 | 113.85 | 0.00 | 1012.31 |
| C9 | C8, absent on 17 and 18 November | 25 | 26 | 2 | 898.46 | 113.85 | 84.62 | 927.69 |
| C10 | A, hired on 31 December 2026 | 27 | 1 | 0 | 30.00 | 5.00 | 0.00 | 35.00 |
| C11 | C10, absent on the 31st | 27 | 1 | 1 | 30.00 | 5.00 | 35.00 | 0.00 |
| C12 | A, December 2026 with the holiday of the 25th | 26 | 26 | 0 | 780.00 | 130.00 | 0.00 | 910.00 |
| C13 | A, December 2026 without holiday | 27 | 26 | 0 | 780.00 | 130.00 | 0.00 | 910.00 |
| C14 | C13, absent 1 to 30 December, back on the 31st | 27 | 26 | 25 | 780.00 | 130.00 | 875.00 | 35.00 |

C8 in full: base salary 780 / 26 × 12 = 360.00 and 1 000 / 26 × 14 = 538.46; transport 60.00 and
53.85.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | The days in service agree with `Agent.statut_au()` on every day of a month, for an agent hired, ended, between two contracts, suspended, back from a suspension and out. Entries not validated change nothing. | D1 |
| B2 | An agent with no counted day in service in the month is left out. | D1 |
| B3 | C1 to C14 give the figures above. | D2 to D8 |
| B4 | A new version of a scale in the middle of the month splits it as a change of grade does; a new échelon of the same grade does not. | D4 |
| B5 | For an agent in service all month, the days of absence are those of the monthly statement, including with sickness in the same month. | D5 |
| B6 | Absences that are paid, cancelled, not validated or out of service deduct nothing; days of sickness are given and deduct nothing. | D5, D12 |
| B7 | A missing grade, amount or item gives a reason and no amount, and leaves the agent out of the totals; a scale amount of zero is computed. | D9 |
| B8 | The amounts read for the calculation are those of `valeur_au()`. | D4, D15 |
| B9 | The number of queries is the same for 2 agents and for 20. | D15 |
| B10 | The migration gives TRA its role and keeps its scales; a TRA that Rémunération changed is left as it is. | D10 |
| S1 | The tab lists the agents with their days and amounts, the totals, and the number of agents with a problem; the search and the filter narrow the list. | D11 |
| S2 | An agent's detail shows the periods, the rates, the absences and the problems. | D11 |
| S3 | The tab says that nothing is stored, and that transport is counted in full during sickness. | D12 |
| S4 | A closed month is not offered, and the API refuses it with its message. | D13 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the list and the detail. |
| P2 | The Administrateur système, the Auditeur and the other services get `403` on both; anonymous gets `401`. |
| P3 | No write is accepted: `POST`, `PUT`, `PATCH` and `DELETE` get `405` or `403`. |
| P4 | Reading the calculation writes nothing to the database. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; TRA has its role and the same versions and amounts as before; the
   other items are unchanged.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul » on the month in progress; the totals agree with the sum
   of the rows.
2. Open the agent with an unjustified absence, the one hired in the month, the one who left and the
   one whose grade changed: each amount agrees with a calculation made by hand from the scales.
3. Enter a new version of a scale: the figures follow.
4. Filter on the agents with a problem: each one has a reason that can be understood.
5. As `demo.direction`: the same figures, with nothing to change.
6. As `demo.auditeur`: `/paie` refused.

Each step passes with no error in the browser console or the server log but the expected refusals.
