# Family allowances and school bonus — validation

How to know phase 6.7 is done and `feature/family-allowances` can be merged. All parts must pass:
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

The grades of 6.4: A at 780 and B at 1 000 a month. Allowances: 20 per child, 30 for the wife. School
bonus per child: A 120, B 200; six children at most; age limit 25. The agents have less than one year
of seniority, so no seniority bonus. No public holiday. Amounts in USD.

**The family** F is a wife and two children, all dependants since 2020.

| # | Case | Month | Days due | Children | Wife | Allowances | Gross total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | A, family F, in service all month | Nov. 2026 | 26 | 2 | yes | 70.00 | 850.00 |
| F2 | F1, a third child born on 2 November | Nov. 2026 | 26 | 2 | yes | 70.00 | 850.00 |
| | | Dec. 2026 | 26 | 3 | yes | 90.00 | 870.00 |
| F3 | F1, a third child born on 1 November | Nov. 2026 | 26 | 3 | yes | 90.00 | 870.00 |
| F4 | F1, divorced on 1 November | Nov. 2026 | 26 | 2 | no | 40.00 | 820.00 |
| F5 | F1, divorced on 2 November | Nov. 2026 | 26 | 2 | yes | 70.00 | 850.00 |
| | | Dec. 2026 | 26 | 2 | no | 40.00 | 820.00 |
| F6 | A, two children born on 1 and 2 November 2001 | Nov. 2026 | 26 | 1 | no | 20.00 | 800.00 |
| | | Dec. 2026 | 26 | 0 | no | 0.00 | 780.00 |
| F7 | A, family F, hired on 15 February 2027, a third child born on the 10th | Feb. 2027 | 14 | 3 | yes | 48.46 | 468.46 |
| F8 | F1, last day 10 November | Nov. 2026 | 9 | 2 | yes | 24.23 | 294.23 |
| F9 | F1, a new scale on 16 November: 40 per child, 60 for the wife | Nov. 2026 | 26 | 2 | yes | 107.69 | 887.69 |

F7: 90 / 26 × 14. F9: 70 / 26 × 12 = 32.31 and 140 / 26 × 14 = 75.38.

**The school bonus**, in November 2026 unless the case says so.

| # | Case | Children | Allowances | School bonus | Gross total |
| --- | --- | --- | --- | --- | --- |
| E1 | F1 | 2 | 70.00 | 240.00 | 1090.00 |
| E2 | A, seven children, no wife | 7 | 140.00 | 720.00 | 1640.00 |
| E3 | F1, grade B from 16 November | 2 | 70.00 | 240.00 | 1208.46 |
| E4 | F8 | 2 | 24.23 | 240.00 | 534.23 |
| E5 | B, one child, hired on 15 February 2027, bonus in February | 1 | 10.77 | 200.00 | 749.23 |
| E6 | A, an only child born on 2 November | 0 | 0.00 | 0.00 | 780.00 |

E2: six children out of seven for the bonus, all seven for the allowances. E3: the grade of the 1st;
base salary 898.46. E5: base salary 1 000 / 26 × 14 = 538.46.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | F1 to F9 and E1 to E6 give the figures above. | D1 to D8, D10 |
| B2 | The cases of 6.4 to 6.6 keep their figures. | D10 |
| B3 | The family counted is that of `enfants_a_charge()` and `conjoint_a_charge()`; entries not validated change nothing. | D2 |
| B4 | Unjustified absence, sickness and maternity change neither amount. | D5, D8 |
| B5 | A missing scale or parameter gives a reason to the agents who need it, and to them only; zero is computed. | D11 |
| B6 | Without its month, the school bonus is 0.00 for everyone. | D6 |
| B7 | A second month in the same year is refused and the first is named; so is a month not started, submitted or closed. Another year is accepted. The mark can be taken off, then set on another month. | D6 |
| B8 | Setting and taking off are in the audit log with their author. | D9 |
| B9 | The number of queries is the same for 2 agents and for 20, dependants included. | D14 |
| S1 | « Calcul » shows the allowances, the school bonus in its month, the totals, and in the detail the family and the day it was counted; no dependant is named. | D12 |
| S2 | « Périodes » shows the mark; the button asks for a confirmation and shows a refusal. | D13 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef set the month and take it off; the Direction RH reads the mark without the button and gets `403` on the action; every other profile gets `403`, anonymous `401`. |
| P2 | The new figures follow the access of « Calcul ». Reading writes nothing to the database. |
| P3 | Two requests at the same time cannot set two months of the same year. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the months of pay, the items and the scales are unchanged.
2. `migrate` again changes nothing; `makemigrations --check` reports nothing.
3. The demo commands, run twice, change nothing the second time.

## 6. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`: « Paie › Calcul »; every total agrees with the sum of the rows.
2. The agents with a wife and children, with children only and with seven children: each amount agrees
   with a calculation made by hand from the dates and the scales.
3. Set the school bonus on the month in progress: « Périodes » shows the mark, « Calcul » the bonus, six
   children for the agent who has seven. Take it off: the bonus is gone.
4. As `demo.direction`: the same figures and the mark, with nothing to change.
5. As `demo.auditeur`: `/paie` refused.
6. The table at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
