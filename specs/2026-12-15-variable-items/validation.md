# Variable items intake — validation

How to know phase 6.9 is done and `feature/variable-items` can be merged. All parts must pass: quality
gates, the hand-worked pay cases, automated tests for every acceptance criterion, the access checks, the
migration on existing data and the browser walkthrough **(asked)**.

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

Each case is one automated test that expects these exact figures. The test writes the expected amounts as
they are here; it never computes them.

The grades, rates and assumptions are those of
[6.8](../2026-12-15-deductions/validation.md): grade A 780, transport 130, housing 260; grade B 1 000, 100,
300; CNSS 5 %, union dues 2 %, IPR 12 % for A and 15 % for B. `N1`, `N2`... are its cases. New values:
interim 130 for A and 200 for B; 8 hours a day; band rates: working day 30 %, night 60 %, weekly rest 100 %,
public holiday 100 %. Amounts in USD, November 2026 (25 counted days) unless the case says so.

The hourly rate is 780 / 26 / 8 = 3.75 for A, and 1 000 / 26 / 8 = 4.8077 for B.

### Overtime

| # | Case | Overtime | Net pay |
| --- | --- | --- | --- |
| V1 | N1, 4 h on working days | 19.50 | 1041.30 |
| V2 | N1, 4 h working day, 2 h 30 night, 3 h weekly rest, 1 h 15 public holiday (Sunday 8 November) | 19.50 + 15.00 + 22.50 + 9.38 = 66.38 | 1088.18 |
| V3 | N2 (grade B), 4 h on working days | 25.00 | 1205.00 |
| V4 | N8 (A, then B from 16 November), 4 h on working days | 19.50 | 1115.69 |

### Interims

| # | Case | Days | Interim | Net pay |
| --- | --- | --- | --- | --- |
| V5 | N1, interim all month | 26 | 130.00 | 1151.80 |
| V6 | N1, interim from 16 to 30 November | 13 | 65.00 | 1086.80 |
| V7 | N1, one interim from 1 to 14 November, another from 16 to 30 | 26 | 130.00 | 1151.80 |
| V8 | N8, interim all month | 12 + 14 | 60.00 + 107.69 = 167.69 | 1263.88 |
| V9 | N4 (3 days of unjustified absence), interim all month | 26 | 130.00 | 1063.90 |
| V10 | N6 (hired on 15 February 2027), interim from that day to the end of the month | 14 | 70.00 | 620.20 |

### Deductions by decision

| # | Case | Deduction | Net pay |
| --- | --- | --- | --- |
| V11 | N1, 10 % for 2 months from 1 November | 78.00 | 943.80 |
| V12 | N1, 10 % for 1 month from 16 November | 39.00 in November, 39.00 in December | 982.80 in each |
| V13 | N4, 10 % for 2 months from 1 November | 69.00 | 864.90 |
| V14 | N1, 100 % for 1 month from 1 November | 631.80 | 390.00 |
| V15 | N1, one of 10 % and one of 20 %, both all month | 78.00 + 156.00 | 787.80 |
| V16 | N8, 10 % for 1 month from 1 November | 89.85 | 1006.34 |

CNSS, IPR and union dues are those of the 6.8 case in every row of the three tables. V14: the base salary 780.00
less 148.20 of contributions leaves 631.80; the housing and the transport stay whole. V16: 10 % of
360.00 + 538.46.

### The statement

| # | Case | Expected |
| --- | --- | --- |
| V17 | N4 in a validated statement; the absence is then cancelled | Net pay still 933.90. Without a statement: 1021.80 |
| V18 | N1, statement validated; 3 days of unjustified absence validated afterwards | Net pay still 1021.80 |
| V19 | V18, and 4 h of overtime validated late; December's statement is validated | December: net pay 1021.80, with the corrections « novembre 2026 » of + 3 days and + 4 h shown and not paid |
| V20 | N7 (last day 10 November), unjustified absence on all 8 days, in a validated statement | 9 days due, 9 of absence; net pay 90.00, the housing alone |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | V1 to V20 give the figures above. | D1 to D18 |
| B2 | The cases of 6.4 to 6.8 keep their figures, with and without a validated statement. | D2, D3 |
| B3 | A statement in draft, awaiting validation or rejected leaves the figures provisional. | D2 |
| B4 | The closing is refused without a validated statement at submission, validation and approval, and accepted with one. A month before the first statement closes without. | D4, D5 |
| B5 | Starting a month and setting the school bonus do not need the statement. | D4 |
| B6 | Pending, rejected and cancelled overtime, and pending or rejected interims and sanctions, pay and withhold nothing. | D1, D13, D15 |
| B7 | A missing item, interim amount, band rate or hours parameter gives a reason to the agents concerned and to no other. | D23 |
| B8 | A new value of `heures_jour_paie` or of a band's rate from the 16th applies from the next month. A value out of bounds is refused. | D8, D10 |
| B9 | Overtime and interims are in the base of an item on « Total brut », and never in that of CNSS, IPR and union dues. | D22 |
| B10 | Net pay = gains + benefits − deductions, and never below zero, over every mix of absence, sickness, hire, exit, promotion, interim and sanctions. | D17, D22 |
| B11 | Overtime of an agent with no day in service in the month is named, with its hours. | D7 |
| B12 | The number of queries is the same for 2 agents and for 20, each with absences, overtime, an interim and a sanction. | D27 |
| S1 | « Calcul » says which of the three sources applies, shows the variables and the part of the deductions by decision, and its totals agree. | D24 |
| S2 | The detail shows the hourly rate, each band, the interim by period, each deduction by decision and the corrections. | D6, D25 |
| S3 | « Périodes » says why the closing cannot be submitted and links to « Relevé pour la paie ». | D26 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | The new figures follow the access of « Calcul »; every other profile gets `403`. Reading writes nothing to the database. |
| P2 | No answer of the pay API holds the type, the reason, the decision or the identifier of a sanction, in the list or in the detail. |
| P3 | Rémunération still gets `403` on the sanctions, and its chef too. |
| P4 | Only the profiles that edit the general parameters change `heures_jour_paie`; the change is audited. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the agents, the months, the statements, the scales and the existing items are
   unchanged; `heures_jour_paie` is 8 and the item `DEC` exists.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. With an item `DEC` already there, the migration leaves it as it is.
4. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul » says « provisoire »; every total agrees with the sum of the
   rows.
2. An agent with overtime, one with an interim and one with a deduction by decision: each amount agrees with a
   calculation made by hand from the scales.
3. « Paie › Périodes »: the closing is refused, with the reason and the link.
4. As `demo.personnel`, then `demo.chef-personnel`: submit and validate the month's statement.
5. As `demo.remuneration`: the message changes, the figures stay the same, and the closing can be submitted.
6. Cancel a validated absence of the month: the figures do not move.
7. As `demo.direction`: the same figures, with nothing to change. As `demo.auditeur`: `/paie` refused.
8. The table at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
