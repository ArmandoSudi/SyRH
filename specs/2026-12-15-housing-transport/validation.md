# Housing and transport — validation

How to know phase 6.6 is done and `feature/housing-transport` can be merged. All parts must pass:
quality gates, the hand-worked pay cases, automated tests for every acceptance criterion, the access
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

The grades of 6.4, with a housing amount. A: base salary 780, transport 130, housing 260, so 30, 5
and 10 a day. B: base salary 1 000, transport 100, housing 300. No public holiday. Amounts in USD.

| # | Case | Days due | Unjustified | Without transport | Housing | Transport paid | Withheld | Deduction | Prestation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L1 | A, November 2026, in service all month | 26 | 0 | 0 | 260.00 | 130.00 | 0.00 | 0.00 | 910.00 |
| L2 | L1, sick 2 to 6 November | 26 | 0 | 5 | 260.00 | 105.00 | 25.00 | 0.00 | 885.00 |
| L3 | L1, maternity all November | 26 | 0 | 26 | 260.00 | 0.00 | 130.00 | 0.00 | 780.00 |
| L4 | A, December 2026, maternity until the 18th | 26 | 0 | 16 | 260.00 | 50.00 | 80.00 | 0.00 | 830.00 |
| L5 | B, November 2026, sick on the 3rd | 26 | 0 | 1 | 300.00 | 96.15 | 3.85 | 0.00 | 1096.15 |
| L6 | L1, unjustified 3 to 5 November, sick 9 and 10 | 26 | 3 | 2 | 260.00 | 120.00 | 10.00 | 105.00 | 795.00 |
| L7 | L1, sick 1 to 10 November, unjustified 11 to 30 | 26 | 18 | 8 | 260.00 | 90.00 | 40.00 | 630.00 | 240.00 |
| L8 | A, hired on 15 February 2027, sick 15 to 17 | 14 | 0 | 3 | 140.00 | 55.00 | 15.00 | 0.00 | 475.00 |
| L9 | A, then B from 16 November 2026, sick 12 to 18 | 26 | 0 | 6 | 281.54 | 87.31 | 26.54 | 0.00 | 985.77 |
| L10 | L1, unjustified all November | 26 | 26 | 0 | 260.00 | 130.00 | 0.00 | 910.00 | 0.00 |
| L11 | L1, a new housing scale on 16 November, A at 520 | 26 | 0 | 0 | 400.00 | 130.00 | 0.00 | 0.00 | 910.00 |
| L12 | A, last day 10 November 2026, sick 5 to 10 | 9 | 0 | 5 | 90.00 | 20.00 | 25.00 | 0.00 | 290.00 |
| L13 | L12, sick 1 to 10 | 9 | 0 | 9 | 90.00 | 0.00 | 45.00 | 0.00 | 270.00 |

L9 in full: housing 10 × 12 = 120.00 and 300 / 26 × 14 = 161.54; three days of sickness in each
part, so transport 5 × 9 = 45.00 and 100 / 26 × 11 = 42.31, out of 60.00 and 53.85.
L7: the agent worked no day, so the 25 counted days make 26, and the difference goes to the
unjustified days, the most numerous (5.5 D5).

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | L1 to L13 give the figures above. | D1 to D9 |
| B2 | The cases of 6.4 and 6.5 keep their figures. | D2, D9 |
| B3 | Transport paid and withheld add up to the transport of the days due, and no period has more days of absence than days due. | D7, D8 |
| B4 | Paid absences, and those cancelled, not validated or out of service, withhold nothing. | D6 |
| B5 | A missing housing amount or item gives a reason and no amount; zero is computed. | D5 |
| B6 | The migration gives LOG its role and keeps its scales; a LOG that Rémunération changed is left. | D4 |
| B7 | The number of queries is the same for 2 agents and for 20. | D12 |
| S1 | The list shows the housing, the transport paid, what is withheld and the days, per agent, with the totals. | D10 |
| S2 | The detail shows the housing, the days of transport paid and the amount withheld; nothing about it without sickness or maternity. The old note is gone. | D11 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the new figures; every other profile gets `403`, anonymous `401`. |
| P2 | No write is accepted, and reading writes nothing to the database. |
| P3 | A closed month is refused. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; LOG has its role and the same versions and amounts as before; the
   other items are unchanged.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul »; every total agrees with the sum of the rows.
2. The agent on sick leave and the one on maternity leave: each amount agrees with a calculation made
   by hand from the dates and the scales.
3. Enter a new version of the housing scale: the figures follow.
4. « Rubriques » shows the housing item with its role, « Barèmes » its scale as before.
5. As `demo.direction`: the same figures, with nothing to change.
6. As `demo.auditeur`: `/paie` refused.
7. The table at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
