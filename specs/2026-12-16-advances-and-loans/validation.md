# Advances and internal loans — validation

How to know phase 6.15 is done and `feature/advances-and-loans` can be merged. All parts must pass **(asked)**:
quality gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The agent is that of [6.10](../2026-12-16-payroll-run/validation.md), in grade A: a net pay of 1 021.80 without a loan.
The first month is December 2026 unless the case says so. The tests write the figures as they are here.

| # | Loan | Withheld | Left after |
| --- | --- | --- | --- |
| L1 | 1 200 over 12 months | December 100.00, net pay 921.80 | 1 100.00 |
| L2 | 1 000 over 3 months | 333.34, 333.34, 333.32, then nothing | 666.66, 333.32, 0.00 |
| L3 | 2 500 over 2 months | 1 021.80, 1 021.80, 456.40; net pay 0.00, 0.00, 565.40 | 1 478.20, 456.40, 0.00 |
| L4 | 300 over 3 months, January suspended | 100.00, 0.00, 100.00, 100.00 in March | 0.00 in March |
| L5 | 1 200 over 12 months, 950 repaid after December | 100.00, 100.00, 50.00 | 150.00 before January, then 50.00, 0.00 |
| L6 | 1 200 over 12 months, 1 100 repaid after December | 100.00, then nothing | 0.00 |
| L7 | 1 200 over 12 months, ended after December | 100.00, then nothing | — |
| L8 | Loan of 1 000 over 1 month and advance of 500 over 1 month | Advance 500.00, loan 521.80 | 0.00 and 478.20 |
| L9 | 1 200 over 12 months from November, promoted to B from 1 November after its closing | The adjustment is +158.20 as without a loan; net pay 1 338.20 − 100.00 = 1 238.20 | 1 000.00 |
| L10 | 1 200 over 12 months, absent without justification all December | 100.00 of the 260.00 of housing | 1 100.00 |
| L11 | 1 200 over 12 months, with 501.80 of trop-perçu left and a net pay of 1 021.80 | Trop-perçu 501.80, loan 100.00, net pay 420.00 | 1 100.00 |
| L12 | 1 200 over 12 months from November, validated after its closing | December 100.00 | 1 100.00 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | L1 to L12 give the figures above. | D4 to D13 |
| B2 | Whatever the cuts and the suspensions, what is withheld adds up to the loan, never more. | D7 to D9 |
| B3 | A loan not validated, rejected or withdrawn withholds nothing. | D1, D5 |
| B4 | A rejected closing gives the instalment back; submitted again, it counts once. | D7 |
| B5 | Deductions above the pay without the loan still stop the closing; a loan never does. | D9 |
| B6 | An entry is refused with its reason: amount, months, first month closed, no reason given, agent gone. | D3 |
| B7 | A change is refused, at its entry and at its validation: above what is left, months submitted, loan repaid, another one waiting. | D13, D14 |
| B8 | A validated loan or change cannot be modified nor deleted. | D5 |
| B9 | The saved lines add up to the totals; the payslip prints the instalment and what is left; a reprint gives the same. | D16 |
| B10 | Each reason for a different instalment has the cause « Prêt ou avance », and none stops the closing. | D18 |
| B11 | The number of queries is the same for 2 loans and for 20. | D21 |
| S1 | The page shows the loans, filters them, and sends the entry and each change; « Calcul » and « Validations » show them. | D15, D17 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef enter loans and changes; the Direction RH reads and gets `403` on every entry. |
| P2 | Every other profile gets `403`; a visitor `401`. |
| P3 | « Validations » gives no amount to a profile that does not open Paie. |

## 5. Migration on existing data

On the scratch database, with its closed months: `migrate` keeps every payslip line; `migrate` again changes nothing;
the closed months read as before. The demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents, each with a loan, and six closed months: « Prêts et avances » and « Calcul » in 3 seconds each,
the submission in 30. The withheld amounts add up to what the loans lost. The database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, record a loan; as `demo.chef-remuneration`, validate it in « Validations ».
2. Read it in « Calcul » and in « État de contrôle »; submit the closing.
3. Have it validated and approved; open the payslip PDF: the instalment, what is left and the net pay are those of
   « Calcul ».
4. Suspend the loan, repay part of it, then close the months up to the last instalment: nothing is withheld afterwards.
5. As `demo.direction`: read, no button to write. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
