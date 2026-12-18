# Bank loan deductions — validation

How to know phase 6.19 is done and `feature/bank-loan-deductions` can be merged. All parts must pass **(asked)**:
quality gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The agent is that of [6.10](../2026-12-16-payroll-run/validation.md), in grade A: a net pay of 1 021.80 without a loan.
They are paid by bank B1 and owe bank B2; December 2026 is the first month unless the case says so. Gone by death on
10 December with 12 days of leave, their final settlement gives a net pay of 679.20 before the loans (6.16 E1). The tests
write the figures as they are here.

| # | Case | Withheld for the bank | Net pay | Left after | Statement of B2 |
| --- | --- | --- | --- | --- | --- |
| K1 | Change of bank, 1 200 over 12 months | 100.00 | 921.80 | 1 100.00 | December: 100.00 |
| K2 | K1 and an ARPTC loan of 1 200 over 12 months | 100.00, after the loan's 100.00 | 821.80 | 1 100.00 | 100.00 |
| K3 | 3 000 over 2 months | 1 021.80, 1 021.80, 956.40 | 0.00, 0.00, 65.40 | 1 978.20, 956.40, 0.00 | 1 021.80, 1 021.80, 956.40 |
| K4 | An ARPTC loan of 2 500 over 2 months and K1's | 0.00: the ARPTC's loan takes 1 021.80 | 0.00 | 1 200.00 | None in December |
| K5 | K1, January suspended | 100.00, 0.00, 100.00 in February | — | 1 000.00 after February | No January statement |
| K6 | K1, 1 050 repaid to the bank after December | 100.00, 50.00, then nothing | — | 0.00 after January | 100.00, 50.00 |
| K7 | Death, 500 due | 500.00 with the final settlement | 179.20 | 0.00 | 500.00 |
| K8 | Death, 1 000 due | 679.20 | 0.00 | 320.80, told « reste dû » | 679.20 |
| K9 | Death, 500 due and 300 left of an ARPTC loan | 379.20, after the loan's 300.00 | 0.00 | 120.80 | 379.20 |
| K10 | K1 and a loan of 600 over 6 months from bank B3, entered later | B2 100.00, B3 100.00 | 821.80 | 1 100.00 and 500.00 | B2 100.00; B3 100.00 |
| K11 | K1, its closing rejected, then submitted again | 100.00 once | 921.80 | 1 100.00 | None while rejected, then 100.00 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | K1 to K11 give the figures above. | D8 to D11 |
| B2 | An entry is refused with its reason: no letter, no bank, bank closed, amount, months, reason, first month taken, no exit by death, agent not in service, paid by the lending bank. | D2 to D6 |
| B3 | A bank loan not validated, rejected or withdrawn withholds nothing. | D1 |
| B4 | A validated bank loan cannot be modified nor deleted; its three changes work as for a loan. | D1, D11 |
| B5 | The next months computed again give no adjustment because of it. | D12 |
| B6 | The statement lists only the loans of its bank; its total is what the payslips withheld under `PRET-BQ` for that bank; « PROVISOIRE » until approval, then the same figures. | D13, D14 |
| B7 | The PDF and the Excel of a statement give the figures of the screen, with no formula. | D15 |
| B8 | The payslip prints the deduction and what is left; the control report has no anomaly because of it. | D17, D18 |
| B9 | The letter is downloaded by the pay profiles only, and never written in the audit log. | D3, D20, D21 |
| B10 | The number of queries is the same for 2 bank loans and for 20, and for 1 bank and 5. | D22 |
| S1 | « Prêts et avances » enters a bank loan with its letter, lists and shows it; « États et déclarations » shows a bank's statement and downloads it; « Validations » shows the letter. | D16, D19 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef enter bank loans and read the statements; the Direction RH reads both and gets `403` on every entry. |
| P2 | Every other profile gets `403` on the loans, the letters and the statements; a visitor `401`. |
| P3 | « Validations » gives no amount nor letter to a profile that does not open Paie. |

## 5. Migration on existing data

On a database made with the code of `main`, with closed months and loans: `migrate` keeps every loan and every payslip
line; `migrate` again changes nothing; the closed months read as before. The demo commands run twice change nothing the
second time.

## 6. Volume check **(asked)**

With 500 fictional agents and six closed months, 100 of them with a bank loan spread over 5 banks: « Prêts et avances »,
« Calcul » and a bank's statement in 3 seconds each outside the ten minutes after a closing, the submission in 30. The
database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, enter a bank loan after a change of bank, with its letter; as `demo.chef-remuneration`, open the
   letter and validate it in « Validations ».
2. Read it in « Calcul »; submit the closing; open the bank's statement, marked « PROVISOIRE »; download its PDF and Excel.
3. Have the closing validated and approved: the statement is final, with the same figures; the payslip PDF prints the
   deduction.
4. A bank loan after a death: read it in the estimate of the final settlement.
5. As `demo.direction`: read, no button to write. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
