# Payslip PDF — validation

How to know phase 6.11 is done and `feature/payslip-pdf` can be merged. All parts must pass: quality gates, the
worked payslips, automated tests for every acceptance criterion, the access checks, the migration on existing
data, the volume check and the browser walkthrough with the pages checked by eye **(asked)**.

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

## 2. Worked payslips **(asked)**

Each case is one automated test: the closing is submitted, the PDF is made, and its text is read back. The test
writes the expected figures as they are here; it never computes them.

The cases are those of [6.10](../2026-12-16-payroll-run/validation.md), with its grades, rates and assumptions.
Amounts in USD, November 2026 unless the case says so. The PDF prints them as « 1 021,80 ».

| # | Case | Lines: days or quantity × rate = amount | Gross total | Benefits | Deductions | Net pay |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | F1 (all month) | Base salary 26 × 30.0000 = 780.00; CNSS 780.00 at 5 % = 39.00; IPR 780.00 at 12 % = 93.60; union dues 780.00 at 2 % = 15.60; housing 26 × 10.0000 = 260.00; transport 26 × 5.0000 = 130.00 | 780.00 | 390.00 | 148.20 | 1021.80 |
| E2 | F2 (grade A, then B from 16 November) | Base salary 12 × 30.0000 = 360.00 and 14 × 38.4615 = 538.46; housing 12 × 10.0000 = 120.00 and 14 × 11.5385 = 161.54; transport 12 × 5.0000 = 60.00 and 14 × 3.8462 = 53.85; the classification is B | 898.46 | 395.39 | 197.66 | 1096.19 |
| E3 | F3 (3 days of unjustified absence) | Absence 3 × 35.0000 = 105.00; taxable base 690.00 | 780.00 | 390.00 | 236.10 | 933.90 |
| E4 | F5 (affiliation pending) | CNSS 0.00, « en cours / pending », there and in the identification | 780.00 | 390.00 | 109.20 | 1060.80 |
| E5 | K1 (two months caught up) | CNSS 39.00, then 39.00 for September and 39.00 for October, named in both languages | 780.00 | 390.00 | 226.20 | 943.80 |
| E6 | V2 of [6.9](../2026-12-15-variable-items/validation.md) (four bands of overtime) | Overtime 19.50, 15.00, 22.50 and 9.38, each with its band and its hours | 846.38 | 390.00 | 148.20 | 1088.18 |
| E7 | N10 of [6.8](../2026-12-15-deductions/validation.md) (a wife and two children) | Family allowances 26 × 2.6923 = 70.00; « Marié / Married »; 2 children | 850.00 | 390.00 | 148.20 | 1091.80 |
| E8 | T2 of [6.21](../2026-12-15-typed-items/validation.md) (3 × 12.50) | The added item 3 × 12.50 = 37.50 | 817.50 | 390.00 | 148.20 | 1059.30 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | E1 to E8 print the figures above. | D2, D6, D8, D9 |
| B2 | Over every mix of grade change, absence, overtime, interim, sanction, added items, school bonus and catch-up, the printed lines are the saved ones, all of them, in their order, and the totals are the saved totals. | D2, D8 |
| B3 | A closed month is printed, then the scales, the labels and order of the items, and the agent's name, grade, function and family change: printed again, the text is the same but for the print date. | D2, D3 |
| B4 | A submitted month and one waiting for the approval are marked provisional; a closed month is not. A live month, a rejected one and a month without figures are refused, each with its reason. | D1, D21 |
| B5 | Every zone of section 7.6 is there, each fixed word in French and in English. | D4 |
| B6 | The logo is on every page, with its proportions, and is stored once in the PDF of the whole staff. | D5 |
| B7 | The employer's share is nowhere on the page. Nothing names a sanction or a dependant. | D10, D12 |
| B8 | An agent without a counted wife has no line of civil status. | D11 |
| B9 | 30 lines fit on one page, with no text under 7 points. 80 lines give a second page with the header, and no line is lost. | D13 |
| B10 | The longest name, function and labels the database accepts stay in their column. « É, œ, ç, ’ » and the non-breaking spaces print. The fonts are inside the PDF. | D14, D15 |
| B11 | The version of the header is the one of the last day of the month paid; before the first version, the first; without any, the logo without an address. | D17 |
| B12 | A version that a closed month prints refuses a correction, and a new version dated in a closed month is refused, the first one excepted. Both say why. A month only in the circuit locks nothing. | D18 |
| B13 | Another logo: PNG and JPEG accepted; another format under a `.png` name, a damaged picture, one above 1 MB or above 4000 pixels refused, on its field. | D20 |
| B14 | The specimen saves nothing, and carries « SPÉCIMEN » and no real agent. | D19 |
| B15 | The PDF of the whole staff has one payslip per saved payslip, by unit then by name, with its bookmarks. | D22 |
| B16 | File names and answer headers are those of D21 and D23. | D21, D23 |
| B17 | The number of queries is the same for 2 agents and for 20. | D27 |
| S1 | « Calcul » and « Périodes » offer the payslips of a saved month, and none for a live one. | D24 |
| S2 | While the PDF is being made, the button shows it and cannot be pressed twice; a refusal shows its reason. | D24 |
| S3 | « En-tête du bulletin » lists the versions, adds, corrects and previews; a locked version says why. | D16 to D19 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH print one payslip and those of the whole staff. |
| P2 | Rémunération and its chef add and correct a header. The Direction RH reads it and gets `403` on every write. |
| P3 | Every other profile, the Administrateur système and the Auditeur included, gets `403` on the payslips, the headers and the specimen; a visitor not signed in gets `401`. |
| P4 | An agent not paid that month gives `404`. |
| P5 | Printing writes nothing to the database. Adding or correcting a header writes its audit entry, seen by the pay profiles only. |
| P6 | The uploaded logo is unreadable on the disk and has no public address. |

## 5. Migration on existing data

On the scratch database already holding the demo data:

1. `migrate` runs without error; the agents, the months and the saved payslips are unchanged.
2. Every closing with figures holds its days of a month of pay (26); those without figures hold none.
3. The payslips of the months closed before the migration print.
4. `migrate` again changes nothing; `makemigrations --check` reports nothing.
5. The demo commands, run twice, change nothing the second time. They also run in order on an empty database.

## 6. Volume check **(asked)**

On a scratch database with a closed month of 500 fictional agents:

| Check | Limit |
| --- | --- |
| The PDF of the whole staff | 30 seconds, where the server stops at 120 |
| The payslip of one agent | 1 second |
| Size of the PDF of the whole staff | 15 MB |

The measures go in the findings. The PDF has 500 payslips, and their net pays add up to the total of the month.
The database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, Claude runs and screenshots:

1. As `demo.remuneration`, « En-tête du bulletin »: enter an address, open the preview, save.
2. « Calcul » of a closed month: the payslip of one agent. Compare each figure with the detail in « Calcul ».
3. « Bulletins de paie » for the whole staff: number of pages, order and bookmarks.
4. The month in progress has no button. Submit its closing: the payslips are marked provisional.
5. As `demo.chef-remuneration`, then `demo.direction`: validate and approve. The payslip no longer has the mark.
6. Change the name of an agent: the payslip of the closed month keeps the old one.
7. Correct the header that the closed month prints: refused, with the reason.
8. As `demo.auditeur`: `/paie` refused, and so is the address of a payslip.
9. « Calcul », « Périodes » and « En-tête du bulletin » at 1280 pixels, in both themes: every column can be read.

**The pages by eye**: turn into pictures the payslips of E1, E2 and E5, one with 30 lines, one provisional and the
specimen. The logo is sharp and not stretched, nothing overlaps or is cut, the columns are aligned, and a print
in black and white can be read.

Each step passes with no error in the browser console or the server log but the expected refusals.
