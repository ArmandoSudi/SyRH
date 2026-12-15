# Typed items and bonuses — validation

How to know phase 6.21 is done and `feature/typed-items` can be merged. All parts must pass: quality gates,
the hand-worked pay cases, automated tests for every acceptance criterion, the access checks, the migration
on existing data and the browser walkthrough **(asked)**.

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

The grades, rates and assumptions are those of [6.8](../2026-12-15-deductions/validation.md): grade A 780,
transport 130, housing 260; grade B 1 000, 100, 300; CNSS 5 %, union dues 2 %, IPR 12 % for A and 15 % for B.
`N1`, `N4`... are its cases, and `V14` is that of [6.9](../2026-12-15-variable-items/validation.md). Amounts in
USD, November 2026 unless the case says so. CNSS, IPR and union dues keep the figures of the 6.8 case in every
row.

### Items per grade

The item is a gain of 60 for A and 90 for B, open since 2015 unless the case says so.

| # | Case | Days | Amount | Net pay |
| --- | --- | --- | --- | --- |
| G1 | N1 | 26 | 60.00 | 1081.80 |
| G2 | N8 (A, then B from 16 November) | 12 + 14 | 27.69 + 48.46 = 76.15 | 1172.34 |
| G3 | N4 (3 days of unjustified absence) | 26 | 60.00 | 993.90 |
| G4 | N6 (hired on 15 February 2027) | 14 | 32.31 | 582.51 |
| G5 | N1, item open from 16 November | 13 | 30.00 | 1051.80 |
| G6 | N1, with 0 for grade A | — | no line | 1021.80 |
| G7 | N1, the item being a deduction | 26 | 60.00 | 961.80 |

### « Taux × base » items

| # | Case | Base | Amount | Net pay |
| --- | --- | --- | --- | --- |
| R1 | N1, gain of 5 % of the base salary | 780.00 | 39.00 | 1060.80 |
| R2 | N4, the same gain | 690.00 | 34.50 | 968.40 |
| R3 | N1, typed gain of 100, and a gain of 10 % of the gross total | 880.00 | 88.00 | 1209.80 |
| R4 | R3, and a deduction of 1 % of the gross total | 968.00 | 9.68 | 1200.12 |
| R5 | N1, benefit of 5 % of the base salary | 780.00 | 39.00 | 1060.80, the gross total staying 780.00 |
| R6 | N1, two gains of 10 % and 5 % of the gross total | 780.00 each | 78.00 + 39.00 = 117.00 | 1138.80 |
| R7 | N4, gain of 10 % of the gross total | 690.00 | 69.00 | 1002.90 |

### Typed items

| # | Case | Amount | Net pay |
| --- | --- | --- | --- |
| T1 | N1, typed gain of 100 | 100.00 | 1121.80 |
| T2 | N1, 3 × 12.50, a gain | 37.50 | 1059.30 |
| T3 | N1, advance of 200 (item `AVA`) | 200.00 | 821.80 |
| T4 | N1, typed benefit of 50 | 50.00 | 1071.80, the gross total staying 780.00 |
| T5 | N1, 1.5 × 3.35, a gain (5.025) | 5.03 | 1026.83 |
| T6 | N6, typed gain of 100 | 100.00, not prorated | 650.20 |
| T7 | V14 (100 % withheld by decision, net 390.00), advance of 200 | 200.00 | 190.00, the decision staying 631.80 |
| T8 | V14, advance of 400 | — | « À compléter », the reason giving an excess of 10.00 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | G1 to G7, R1 to R7 and T1 to T8 give the figures above. | D3 to D14, D22, D23 |
| B2 | The cases of 6.4 to 6.9 keep their figures. | D1 |
| B3 | Each of the four modes works with each of the four natures, and the amount lands where D1 says. An employer share never changes the net pay. | D1 |
| B4 | A new amount per grade or a new grade applies from its day. A new rate, or a rate item opened during the month, applies from the next month. | D3, D8 |
| B5 | Refused, each with its message on its field: a value of zero or below, or with three decimals; an amount for a quantity item and the reverse; a missing reason; a second entry for the same agent, item and month; an item computed by SyRH or closed on the 1st; an agent with no day in service. | D12, D13, D15 |
| B6 | Adding, correcting and removing are refused in a month not started, submitted or closed, and work again after a rejection. | D16 |
| B7 | An entry for several agents saves all or none, and the refusal names the agents concerned. | D17 |
| B8 | A removed entry no longer counts and is in the audit log, as are an addition and a correction. | D18, D29 |
| B9 | An item with entries refuses a new nature, mode or base, and accepts a new label or order. | D20 |
| B10 | CNSS, IPR and union dues do not move with any added item, whatever its tags « Imposable » and « Cotisable ». | D21 |
| B11 | Net pay = gross total + benefits − deductions, and never below zero, over every mix of added items, absence, hire, exit and sanction. An excess gives its reason. | D1, D23 |
| B12 | A missing grade amount, a missing rate and an item closed since the entry give a reason to the agents concerned. An employer share without a value stops nobody. | D24 |
| B13 | An entry for an agent left without a day in service is named in « Calcul », with its item and amount. | D25 |
| B14 | The number of queries is the same for 2 agents and for 20, and for 1 item and for 5. | D30 |
| S1 | « Éléments du mois » lists, searches, filters, adds for several agents, corrects and removes; its totals agree with its rows. | D26 |
| S2 | In a locked month, the page shows the entries and the reason, without any button. | D16, D26 |
| S3 | « Calcul » shows the added items in « Variables », « Avantages » and « Retenues », its totals agree with its rows, and the detail gives each item. | D27, D28 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef add, correct and remove entries. |
| P2 | The Direction RH reads them and gets `403` on every write. |
| P3 | Every other profile, the Administrateur système and the Auditeur included, gets `403` on reading and writing; a visitor not signed in gets `401`. |
| P4 | Reading « Calcul » or « Éléments du mois » writes nothing to the database. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the agents, the months, the items and the scales are unchanged, and the net pay of
   every agent is the same before and after, unless an open item had no effect until now: list these items.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`, « Rubriques » and « Barèmes »: add a gain per grade with its scale; it shows in « Calcul »
   for every agent, with the amount of their grade.
2. « Éléments du mois »: enter a bonus for three agents at once, a quantity × rate for one, and an advance. Try a
   second entry for the same agent and item: refused, on its field.
3. « Calcul »: each amount agrees with a calculation made by hand, and every total with the sum of the rows.
4. Enter an advance above the net pay: the agent becomes « À compléter », with the excess. Correct it: the agent
   comes back.
5. Remove an entry: it leaves the list and the calculation.
6. Submit the closing: « Éléments du mois » is locked and says why. As `demo.chef-remuneration`, read the entries,
   then reject the closing: the entries can be changed again.
7. As `demo.direction`: the entries, without any button. As `demo.auditeur`: `/paie` refused.
8. « Calcul » and « Éléments du mois » at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
