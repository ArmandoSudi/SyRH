# Final settlement — validation

How to know phase 6.16 is done and `feature/final-settlement` can be merged. All parts must pass **(asked)**: quality
gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on existing
data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The agent is that of [6.10](../2026-12-16-payroll-run/validation.md), in grade A: 780 of base salary (30 a day), 260 of
housing, 130 of transport. December 2026 is the month in progress. Gone on 10 December, they are due 8 days: 240 + 80 + 40
− 40.80 of contributions = 319.20. The tests write the figures as they are here.

| # | Case | Net pay of December |
| --- | --- | --- |
| E1 | Gone on 10 December, 12 days of leave | 319.20 + 360.00 = 679.20 |
| E2 | Gone on 10 November, closed; 12 days | 360.00, with 0 day; nothing in January |
| E3 | E1 and an indemnity of 780 | 1 459.20 |
| E4 | E3 and a loan of 1 200 over 12 months from November, of which 1 100 is left | 359.20; the loan is repaid |
| E5 | E1 and a loan of 2 400 over 12 months from December | 0.00; 1 720.80 still owed |
| E6 | Gone on 30 November, closed, with three days of absence recorded late (−87.90); 12 days | 272.10 |
| E7 | E6 with 1 day of leave | 0.00; trop-perçu of 57.90 still owed |
| E8 | Grade B (1 000), gone on 30 November, closed; 12 days | 461.54 |
| E9 | E2 with 2.5 days | 75.00 |
| E10 | Gone on 30 November, closed with the CNSS pending (39.00), affiliated since; 12 days | 321.00 |
| E11 | E2, then in January a second décompte: 0 day, an indemnity of 100 | 100.00 in January |
| E12 | E1 and a deduction of 50 | 629.20 |
| E13 | E5 with the loan suspended in December, and one of 100 beginning in March | 0.00; both are withheld in order |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | E1 to E13 give the figures above. | D7 to D12 |
| B2 | The proposal is the balance on the last day of service, never below zero, less the days already paid. | D3, D6 |
| B3 | An entry is refused with its reason: no exit, another one open, days, item, amount, reason, deduction too large. | D2 to D6, D12 |
| B4 | A décompte not validated, rejected, withdrawn or cancelled pays nothing. | D1, D5 |
| B5 | The validation is refused when the balance of leave has changed. | D3 |
| B6 | A validated décompte cannot be modified nor deleted; it can be cancelled until a closing holds it. | D5 |
| B7 | A rejected closing gives it back; submitted again, it counts once. | D7 |
| B8 | The next months computed again give no adjustment because of it. | D13 |
| B9 | The saved lines add up to the totals; the payslip prints the settlement; a reprint gives the same. | D18 |
| B10 | The control report has no anomaly because of it, that month nor the next. | D19 |
| B11 | After a death, the agent is left out of the transfer, with the heirs. | D15 |
| B12 | The number of queries is the same for 2 exits and for 20. | D22 |
| S1 | The page shows the exits and the décomptes, and sends the entry with its estimate; « Calcul » and « Validations » show them. | D16, D17 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef prepare décomptes; the Direction RH reads and gets `403` on every entry. |
| P2 | Every other profile gets `403`; a visitor `401`. |
| P3 | « Validations » gives no amount to a profile that does not open Paie. |

## 5. Migration on existing data

On the scratch database, with its closed months: `migrate` keeps every payslip line; `migrate` again changes nothing;
the closed months read as before. The demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents and six closed months, 50 of them gone with a décompte to pay: « Décomptes finals » and
« Calcul » in 3 seconds each outside the ten minutes after a closing, the submission in 30. The database is deleted
afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, prepare the décompte of an agent gone, read its estimate, save it; as
   `demo.chef-remuneration`, validate it in « Validations ».
2. Read it in « Calcul » and in « État de contrôle »; submit the closing.
3. Have it validated and approved; open the payslip PDF: its lines and its net pay are those of the estimate.
4. An agent who died: their pay is left out of « Virements », with the heirs.
5. As `demo.direction`: read, no button to write. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
