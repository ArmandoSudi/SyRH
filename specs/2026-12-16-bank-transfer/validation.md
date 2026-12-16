# Bank transfer — validation

How to know phase 6.13 is done and `feature/bank-transfer` can be merged. All parts must pass **(asked)**: quality
gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on existing
data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

November 2026 is closed. Five agents, with the grades of [6.10](../2026-12-16-payroll-run/validation.md): A gives a
net pay of 1 021.80, B of 1 180.00. The tests write the figures as they are here.

| Agent | Net pay | Account on the day of the order |
| --- | --- | --- |
| Ann | 1 021.80 | BCF, validated |
| Ben | 1 180.00 | BCF, validated; a change to BIK waits |
| Cam | 1 021.80 | BIK, validated |
| Dan | 1 021.80 | none |
| Eve | 1 180.00 | BIK, waiting |

| # | Step | BCF | BIK | Transferred | Left to pay |
| --- | --- | --- | --- | --- | --- |
| T1 | First order | Ann, Ben: 2 201.80 | Cam: 1 021.80 | 3 223.60 | 2 201.80 (Dan, Eve) |
| T2 | Eve's account validated, second order | | Eve: 1 180.00 | 4 403.60 | 1 021.80 (Dan) |
| T3 | Ann's transfer returned | | | 3 381.80 | 2 043.60 (Ann, Dan) |
| T4 | Ann has a validated BIK account, third order | | Ann: 1 021.80 | 4 403.60 | 1 021.80 (Dan) |

The net pay of the month is 5 425.40 at each step.

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | T1 to T4 give the files, the totals and the reasons above. | D9 to D17 |
| B2 | An entered account is submitted, and counts only once validated; its author cannot validate it. | D1, D2 |
| B3 | A validated account cannot change, by the API, the model or the admin. | D3, D6 |
| B4 | A rejected entry is corrected and submitted again, or withdrawn; the number of a withdrawn one is free. | D4 |
| B5 | A second entry is refused while one is open. | D5 |
| B6 | No order for a month not closed, without figures, or with nobody to pay. | D8 |
| B7 | A change of name, account or grade after the order changes nothing in its file. | D14, D19 |
| B8 | The database refuses two active lines for a payslip; two orders at once make one. | D15 |
| B9 | A closed bank leaves its agents out; a net pay of zero is in no file. | D11, D13 |
| B10 | The file: three columns, numbers kept as text with their zeros, amounts as numbers, no formula. | D18 |
| B11 | The number of queries is the same for 2 agents and for 20. | D22 |
| S1 | The accounts tab lists, filters, enters, corrects and withdraws; a refusal shows its reason. | D1 to D5 |
| S2 | The transfers tab shows the totals, the banks, who is left out and why; makes an order; downloads a file. | D8 to D19 |
| S3 | « Validations » shows the new account and the one it replaces. | D7 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération and its chef enter accounts and make orders; the Direction RH reads, and gets `403` on writing. |
| P2 | Only the chef marks a returned transfer: Rémunération and the Direction RH get `403`. |
| P3 | Every other profile, the Administrateur système and the Auditeur included, gets `403`; a visitor `401`. |
| P4 | « Validations » gives no account number to a profile that does not open Paie. |
| P5 | An account, an order and a returned transfer each write an audit entry of the Paie module. |

## 5. Migration on existing data

On the scratch database: `migrate` keeps every account, which counts as validated; `migrate` again changes nothing. The
demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents: the page of a month in 2 seconds, making an order in 5, a file in 2, the list of accounts
in 2. The database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, enter an account for an agent without one. As `demo.chef-remuneration`, read it in
   « Validations », reject it. Correct it, then have it validated.
2. Make the order of a closed month. Open each Excel file: its total is that of the page, and the totals add up to
   the net pay of the month.
3. Make the additional order for the agent just validated.
4. As the chef, mark a returned transfer; the agent is to be paid again.
5. As `demo.direction`: read and download, no button to write. As `demo.auditeur`: `403`.
6. At 1280 pixels and at 390, in both themes.
