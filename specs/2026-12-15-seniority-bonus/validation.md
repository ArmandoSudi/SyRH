# Seniority bonus — validation

How to know phase 6.5 is done and `feature/seniority-bonus` can be merged. All parts must pass:
quality gates, the hand-worked pay cases, automated tests for every acceptance criterion, the access
checks and the browser walkthrough **(asked)**.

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

The grades of 6.4, with a seniority amount per year. A: base salary 780, transport 130, seniority
6.50. B: base salary 1 000, transport 100, seniority 10. No public holiday. Amounts in USD.

| # | Case | Years | Days due | Base salary | Bonus | Gross total |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | A, hired 1 November 2018, November 2026: the anniversary is on the 1st | 8 | 26 | 780.00 | 52.00 | 832.00 |
| A2 | A, hired 2 November 2018, November 2026: the anniversary is on the 2nd | 7 | 26 | 780.00 | 45.50 | 825.50 |
| A3 | A2, December 2026 | 8 | 26 | 780.00 | 52.00 | 832.00 |
| A4 | A, hired 15 February 2027, February 2027 | 0 | 14 | 420.00 | 0.00 | 420.00 |
| A5 | A, hired 1 January 2016, last day 10 November 2026 | 10 | 9 | 270.00 | 22.50 | 292.50 |
| A6 | A, hired 1 January 2016, suspended from 16 November 2026 | 10 | 13 | 390.00 | 32.50 | 422.50 |
| A7 | A1, grade B from 16 November 2026 (12 days, then 14) | 8 | 26 | 898.46 | 67.08 | 965.54 |
| A8 | A1, absent without justification 3 to 5 November | 8 | 26 | 780.00 | 52.00 | 832.00 |
| A9 | A1, absent without justification all November | 8 | 26 | 780.00 | 52.00 | 832.00 |
| A10 | A1, in disponibilité from 1 November 2020 to 31 October 2021 (365 days not counted) | 7 | 26 | 780.00 | 45.50 | 825.50 |
| A11 | A10, in détachement instead | 8 | 26 | 780.00 | 52.00 | 832.00 |
| A12 | A, hired 1 January 2016, back from détachement on 16 November 2026 | 10 | 14 | 420.00 | 35.00 | 455.00 |
| A13 | A1, a new seniority scale on 16 November 2026, A at 13 (12 days, then 14) | 8 | 26 | 780.00 | 80.00 | 860.00 |
| A14 | B, hired 1 January 2019, last day 10 November 2026 | 7 | 9 | 346.15 | 24.23 | 370.38 |

A7 in full: 6.50 × 8 / 26 × 12 = 24.00 and 10 × 8 / 26 × 14 = 43.08. A13: 24.00 and 56.00.
The prestation of A8 is 805.00 and that of A9 is 0.00, as in cases C2 and C4 of 6.4.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | A1 to A14 give the figures above. | D1 to D7 |
| B2 | The cases C1 to C14 of 6.4 keep their figures. | D6, D7 |
| B3 | The years are those of `anciennete_au()` on the first day of the month. | D2 |
| B4 | With a completed year, a missing amount or item gives a reason and no amount; a scale amount of zero is computed. Without one, the agent is computed with a bonus of 0.00. | D8 |
| B5 | A new seniority scale in the month does not split that of an agent without a completed year. | D4 |
| B6 | Sickness and maternity leave the bonus whole. | D6 |
| B7 | The number of queries is the same for 2 agents and for 20. | D10 |
| S1 | The list shows the bonus and the gross total, per agent and in the totals, and says what the gross total does not hold yet. | D7, D9 |
| S2 | The detail shows the years and, in each period, the amount per year and the bonus; no line without a completed year. | D9 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the bonus in the list and the detail; every other profile gets `403`, anonymous `401`. |
| P2 | No write is accepted, and reading writes nothing to the database. |
| P3 | A closed month is refused. |

## 5. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul »; the totals of the bonus and of the gross total agree
   with the sum of the rows.
2. The promoted agent, the one hired in the month and the one who left: each bonus agrees with a
   calculation made by hand from the hiring date and the scale.
3. Enter a new version of the seniority scale: the figures follow.
4. As `demo.direction`: the same figures, with nothing to change.
5. As `demo.auditeur`: `/paie` refused.
6. The table at laptop width: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
