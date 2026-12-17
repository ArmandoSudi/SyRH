# Payroll registers and statutory returns — validation

How to know phase 6.17 is done and `feature/registers-and-returns` can be merged. All parts must pass **(asked)**:
quality gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The agents are those of [6.10](../2026-12-16-payroll-run/validation.md): in grade A, 780 of base salary, 260 of housing,
130 of transport; in grade B, 1 000, 300 and 100. CNSS 5 %, ARPTC's share 13 %, union dues 2 %. For the cases, the INPP
is at 3 % and the ONEM at 0.2 %. The tests write the figures as they are here.

| # | Case | Expected |
| --- | --- | --- |
| G1 | Journal, full month in grade A | base 780.00, gross 780.00, CNSS 39.00, IPR 93.60, others 15.60, deductions 148.20, benefits 390.00, net 1 021.80, ARPTC 126.36 |
| G2 | Journal, full month in grade B | base 1 000.00, CNSS 50.00, IPR 150.00, others 20.00, deductions 220.00, benefits 400.00, net 1 180.00, ARPTC 162.00 |
| G3 | CNSS, the two of them | 780.00: 39.00 + 101.40 = 140.40; 1 000.00: 50.00 + 130.00 = 180.00 |
| G4 | DGI, the two of them | 780.00 at 12 %: 93.60; 1 000.00 at 15 %: 150.00 |
| G5 | INPP and ONEM, the two of them | 23.40 and 30.00; 1.56 and 2.00 |
| G6 | Promoted from A to B in December from 1 November, closed | earlier months, November: CNSS base 220.00, 11.00 + 28.60; IPR base 220.00, no rate, 56.40; INPP 6.60; ONEM 0.44 |
| G7 | Affiliation pending in November, grade A | CNSS, pending part: base 780.00, agent 0.00, ARPTC 101.40. In December: 39.00 for November, no share of the ARPTC |
| G8 | G1 without a rate for the ONEM | base 780.00, amount « à renseigner », a notice |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | G1 to G8 give the figures above. | D5, D10 to D14 |
| B2 | The totals of the three registers are those of the closing; the parts of a return add up to its total, and to the items of its body in the summary. | D3, D13 |
| B3 | The livre has the lines of every payslip, with the wording, quantities and rates of the PDF. | D4 |
| B4 | The summary separates the adjustments; a bureau counts for its service, a direction for itself. | D6, D7 |
| B5 | No figures before the submission, after a rejection, or for a month closed without figures. | D1 |
| B6 | « PROVISOIRE » until the approval, then no more. | D2 |
| B7 | A closed month gives the same documents after the scales, the grade and the posting changed. | D1 |
| B8 | « Organisme » is refused for a gain or a benefit; the migration sets it, adds two items, and adds nothing when run twice or when the code is taken. | D8, D9 |
| B9 | The Excel file has one row per line with its agent, figures as numbers, and no formula from a text. | D16 |
| B10 | A final settlement with 0 day is in the registers, and in no return. | D4, D10 |
| B11 | The number of queries is the same for 2 agents and for 20. | D18 |
| S1 | The page lists the months with figures and the seven documents, shows the tables and the notices, and downloads both files. | D15 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read and download the seven documents. |
| P2 | Every other profile gets `403`; a visitor `401`. |
| P3 | Only Rémunération and its chef change « Organisme ». |

## 5. Migration on existing data

On the scratch database, with its closed months: `migrate` keeps every payslip line and gives the documents of the closed
months; `migrate` again changes nothing. The demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents and six closed months: each document on the screen in 3 seconds, each file in 30. The database
is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, read the seven documents of a closed month, filter by agent, download each file and open it.
2. The month in progress is not offered; submitted, it is there with « PROVISOIRE ».
3. The total of the journal is the net pay of « Périodes ».
4. In « Rubriques », change the « Organisme » of an item; the return follows.
5. As `demo.direction`: read and download. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
