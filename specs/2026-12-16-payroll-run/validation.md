# Payroll run — validation

How to know phase 6.10 is done and `feature/payroll-run` can be merged. All parts must pass: quality gates, the
hand-worked pay cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough **(asked)**.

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

Each case is one automated test that expects these exact figures. The test writes the expected amounts as they
are here; it never computes them.

The grades, rates and assumptions are those of [6.8](../2026-12-15-deductions/validation.md): grade A 780,
transport 130, housing 260; grade B 1 000, 100, 300; CNSS 5 %, union dues 2 %, IPR 12 % for A and 15 % for B.
`N1`, `N4`... are its cases, and `V14` is that of [6.9](../2026-12-15-variable-items/validation.md). Amounts in
USD, November 2026 unless the case says so.

### Saved figures

The closing is submitted, then the saved lines are read.

| # | Case | Saved lines | Deductions | Net pay |
| --- | --- | --- | --- | --- |
| F1 | N1 | Base salary 780.00 (26 days); housing 260.00; transport 130.00; CNSS 39.00; IPR 93.60; union dues 15.60 | 148.20 | 1021.80 |
| F2 | N8 (A, then B from 16 November) | Base salary 360.00 (12 days) and 538.46 (14 days); housing 120.00 and 161.54; transport 60.00 and 53.85; CNSS 44.92; IPR 134.77; union dues 17.97 | 197.66 | 1096.19 |
| F3 | N4 (3 days of unjustified absence) | Base salary 780.00; housing 260.00; transport 130.00; absence 105.00 (3 days); CNSS 34.50; IPR 82.80; union dues 13.80 | 236.10 | 933.90 |
| F4 | N9 (5 days of sickness) | As F1, with transport 105.00 (21 days) | 148.20 | 996.80 |
| F5 | N3 (affiliation pending) | As F1, with CNSS 0.00, marked pending, on a base of 780.00 at 5 % | 109.20 | 1060.80 |

| # | Case | Expected |
| --- | --- | --- |
| F6 | F1 submitted, then the base salary of A goes to 900 from 1 November by a new version, the agent changes name and gets a child | Saved: 1021.80, the old name, no child. Same after the approval |
| F7 | F6, the closing being rejected | « Calcul » is live: 900.00 of base salary, the new name, the child |
| F8 | F7 submitted again | New figures saved; those of F1 are still with the rejected submission |

### CNSS catch-up

September and October 2026 are closed with their figures while the affiliation was pending, as N3 each month,
unless the case says so. The affiliation starts on 1 November 2026.

| # | Case | Caught up | Net pay |
| --- | --- | --- | --- |
| K1 | N1 | 39.00 + 39.00 = 78.00 | 943.80 |
| K2 | N1, October alone being pending, with 3 days of unjustified absence | 34.50 | 987.30 |
| K3 | N1, October alone being pending, the agent being then of grade B | 50.00 | 971.80 |
| K4 | N1, October alone being pending, with a CNSS rate of 6 % from 1 November | 39.00, and 46.80 for November | 975.00 |
| K5 | N1, affiliated from 2 November | 0.00 in November; in December, three months: 117.00 | 1060.80, then 904.80 |
| K6 | V14 (100 % withheld by decision, net 390.00), with 12 pending months | 10 months: 390.00; 2 months, 78.00, wait | 0.00 |
| K7 | K1 closed, then December | None | 1021.80 |
| K8 | K1 rejected, then submitted again | 78.00, once | 943.80 |
| K9 | N1, September having no figures and October being pending | 39.00 | 982.80 |

In K1, the IPR stays 93.60 and the union dues 15.60.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | F1 to F8 and K1 to K9 give the figures above. | D1 to D7, D15 to D19 |
| B2 | The cases of 6.4 to 6.9 and 6.21 keep their figures. | D18 |
| B3 | With one agent « À compléter », the submission is refused and names them, and nothing is saved: no closing, no operation, no payslip. | D1, D2 |
| B4 | An employer share without a rate, and an entry or overtime of an agent with no day in service, do not stop the submission. | D2 |
| B5 | Over every mix of grade change, absence, sickness, overtime, interim, sanction, added items, school bonus and catch-up, the saved lines add up to the saved totals, and the saved totals are those of « Calcul ». | D8 |
| B6 | Changing or deleting a saved payslip or line is refused, in the code; a net pay that does not agree is refused by the database. | D8, D10 |
| B7 | A closing without figures cannot be validated nor approved, and can be rejected then submitted again. | D5 |
| B8 | A used scale version refuses a correction while its month is in the circuit or closed, and accepts it after a rejection. A new version is accepted. | D12, D14 |
| B9 | A used item refuses a new nature, mode, role or base, and accepts a new label, order or closing date. | D13 |
| B10 | Two submissions at the same time save the month once. | D1 |
| B11 | The submission writes one audit entry with the number of agents and the total net pay. | D11 |
| B12 | The number of queries is the same for 2 agents and for 20, for the live calculation, the submission and the reading of a saved month. | D26 |
| S1 | « Calcul » offers the closed months, tells a simulation from saved figures, and says when a month has none. | D21 |
| S2 | A saved month shows the same rows, totals and details as before its submission. | D9 |
| S3 | Submitting shows the four figures first; with agents « À compléter », it gives their number and the link, and cannot be confirmed. | D22 |
| S4 | « Périodes » shows the four figures of a saved month. « Validations » shows none. | D23, D24 |
| S5 | « Calcul » shows the catch-up in « Retenues », in the totals and in the detail, with the months that wait. | D18, D19 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the saved months. |
| P2 | Every other profile, the Administrateur système and the Auditeur included, gets `403`; a visitor not signed in gets `401`. |
| P3 | Only those who can submit a closing save figures. No address writes or changes them otherwise. |
| P4 | Reading « Calcul », live or saved, writes nothing to the database. |
| P5 | The audit entry of the submission is seen by the pay profiles only, as the other entries of `paie`. Nothing saved names a sanction or a dependant. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the agents, the months, the items, the scales and the entries are unchanged, and
   the net pay of every agent in the month in progress is the same before and after.
2. The months already closed stay closed, without figures, and « Calcul » says so.
3. `migrate` again changes nothing; `makemigrations --check` reports nothing.
4. The demo commands, run twice, change nothing the second time. They also run in order on an empty database.

## 6. Volume check **(asked)**

On a scratch database with 500 fictional agents that can all be computed, ten of them with two pending months:

| Check | Limit |
| --- | --- |
| Submitting the closing | 30 seconds, where the server stops at 120 |
| « Calcul » of the month in progress | 10 seconds |
| « Calcul » of a saved month | 3 seconds |

The measured times go in the findings. The 500 net pays add up to the total shown. The database is deleted
afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`, « Calcul » of the month in progress: marked as a simulation, with the CNSS catch-up of
   the demo agent, checked by hand.
2. « Périodes », « Soumettre la clôture » with an agent « À compléter »: no button to submit; the link leads to
   « Calcul ». Complete the agent's file, and the four figures show.
3. Submit: « Calcul » shows the saved figures, the same as before. « Périodes » shows the four figures.
4. « Barèmes »: correcting a version the month uses is refused, with the reason; a new version from the next month
   is accepted.
5. As `demo.chef-remuneration`: the saved figures, then a rejection. « Calcul » is a simulation again. Submit again.
6. Validate as the chef, then approve as `demo.direction`: the month is closed. Change an agent's name: the closed
   month keeps the old one.
7. A month closed with its figures by the demo data opens in « Calcul »; a month without figures says so.
8. As `demo.auditeur`: `/paie` refused.
9. « Calcul » and « Périodes » at 1280 pixels: every column can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
