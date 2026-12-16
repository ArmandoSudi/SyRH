# Retroactive adjustments — validation

How to know phase 6.14 is done and `feature/retroactive-adjustments` can be merged. All parts must pass **(asked)**:
quality gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The grades and the rates are those of [6.10](../2026-12-16-payroll-run/validation.md): A gives a net pay of 1 021.80, B
of 1 180.00. November 2026 is closed with the agent in grade A, unless the case says so; the change is recorded
afterwards, and December is computed. The tests write the figures as they are here.

| # | Recorded after the closing | Adjustment | December |
| --- | --- | --- | --- |
| R1 | Promoted to B from 1 November | Base +220.00; housing +40.00; transport −30.00; CNSS +11.00; IPR +56.40; union dues +4.40: **+158.20** | 1 338.20 |
| R2 | R1 from 1 October, October closed too | +158.20 twice | 1 496.40 |
| R3 | Promoted to B from 16 November | +74.39 | 1 254.39 |
| R4 | 3 days of unjustified absence in November | Absence +105.00; CNSS −4.50; IPR −10.80; union dues −1.80: **−87.90** | 933.90 |
| R5 | The absence of R4, paid in November, cancelled | +87.90 | 1 109.70 |
| R6 | A child born on 10 October | October not closed here; November +20.00 | 1 061.80 |
| R7 | Base salary of A at 800 from 1 November | Base +20.00; CNSS +1.00; IPR +2.40; union dues +0.40: **+16.20** | 1 054.20 |
| R8 | Hired from 1 November, recorded late | The whole month: +1 021.80 | 2 043.60 |
| R9 | Absent without justification all of October and November, both closed | −761.80 twice | 0.00, and 501.80 left |
| R10 | R9 closed, then January | 501.80 withheld | 520.00 |
| R11 | R1 closed, then January | None | 1 180.00 |
| R12 | R11, with 3 days of unjustified absence in November | −101.53 | January 1 078.47 |
| R13 | R1, November paid with the affiliation pending, affiliated from 1 December | +158.20, and the catch-up 39.00 | 1 299.20 |
| R14 | R1, the affiliation still pending in December, then affiliated from 1 January | +169.20, without CNSS; in January, 50.00 for each month | 1 399.20, then 1 080.00 |
| R15 | Gone on 31 October, recorded late | −1 021.80, named, not withheld | Not paid |
| R16 | 4 hours of overtime on a working day of November, at +30 % | +19.50 | 1 041.30 |

In R9, a month of absence leaves the housing, 260.00, and no contribution.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | R1 to R16 give the figures above. | D1 to D12 |
| B2 | The saved lines add up to the totals of the payslip, with and without adjustments. | D3, D13, D14 |
| B3 | An adjustment is paid once: the next month has none. After a rejection it comes back, once. | D1, D13 |
| B4 | Nothing changed: no adjustment, and no closed month computed again. | D20 |
| B5 | Finding who may have changed misses nobody: for each kind of change, the result is the same as computing everyone again. | D20 |
| B6 | A correction counts only once its statement is validated. | D5 |
| B7 | A month opened ahead has no adjustment; a month that can no longer be computed stops the closing. | D7, D8 |
| B8 | A file altered by hand is one anomaly, « Rappel », that stops the closing until it is justified. A validated event is none. | D16, D17 |
| B9 | The payslip names the month of each adjustment, and its totals are those saved. | D15 |
| B10 | The number of queries is the same for 2 agents and for 20. | D21 |
| S1 | « Calcul » shows the total, the agent's months, lines, causes and trop-perçu, and the agents no longer in service. | D18 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the adjustments in « Calcul » and the control report. |
| P2 | Every other profile gets `403`; a visitor `401`. No address lets anyone write an adjustment. |
| P3 | No dependant's name, no reason of exit and no sanction appears in a cause. |

## 5. Migration on existing data

On the scratch database, with its closed months: `migrate` keeps every payslip line; `migrate` again changes nothing;
the closed months read as before. The demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents and six closed months: « Calcul » with nothing changed, in 3 seconds; with 20 late promotions,
in 5; with a scale dated six months back, the page and the submission in 30 each. The database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, read the adjustments in « Calcul »: the total, an agent's months, lines and causes.
2. Read them in « État de contrôle »; justify the one without an event; submit the closing.
3. Have it validated and approved; open the payslip PDF: its lines and its net pay are those of « Calcul ».
4. Start the next month: no adjustment is left.
5. As `demo.direction`: read, no button to write. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
