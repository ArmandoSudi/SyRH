# Control report — validation

How to know phase 6.12 is done and `feature/control-report` can be merged. All parts must pass **(asked)**: quality
gates, the worked differences, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked differences **(asked)**

Each case is one automated test. The test writes the expected figures as they are here; it never computes them.
November 2026 is closed, December is compared with it. Grades and rates of
[6.10](../2026-12-16-payroll-run/validation.md): grade A pays 780 base, 260 housing, 130 transport, 6.50 per year;
grade B 1 000, 300, 100, 10. CNSS 5 %; IPR 12 % up to 800, 15 % above; union dues 2 %. A full month of grade A gives
a net pay of 1 021.80. Effects are on the net pay, in USD.

| # | December | Effects by item | Net pay | Cause |
| --- | --- | --- | --- | --- |
| E1 | As November | none | the agent is not listed | |
| E2 | Grade B from 1 December | base +220.00; housing +40.00; transport −30.00; CNSS −11.00; IPR −56.40; union −4.40 | +158.20 | Grade |
| E3 | 3 days of unjustified absence | absence −105.00; CNSS +4.50; IPR +10.80; union +1.80 | −87.90 | Absence |
| E4 | 2 days of sickness | transport −10.00 | −10.00 | Sickness |
| E5 | Hired 1 December 2025 | seniority +6.50 | +6.50 | Annuité |
| E6 | A child born 10 November 2026 | allowances +20.00 | +20.00 | Dependants |
| E7 | A child born in 2020, recorded once November is closed | allowances +20.00 | +20.00 | Dependants, recorded late |
| E8 | Hiring date corrected from 1 June 2026 to 1 June 2025 | seniority +6.50 | +6.50 | **Anomaly**, annuité |
| E9 | The grade corrected by hand from A to B | as E2 | +158.20 | **Anomaly**, grade, once |
| E10 | An entry of 100.00 | the item +100.00 | +100.00 | Typed item, with its reason |
| E11 | Hired on 1 December | | +1 021.80 | Entry |
| E12 | Gone on 30 November | | −1 021.80 | Exit |
| E13 | CNSS number from 1 December | CNSS −39.00; catch-up −39.00 | −78.00 | Affiliation; catch-up |
| E14 | Grade A at 800 from 1 December | base +20.00; CNSS −1.00; IPR −2.40; union −0.40 | +16.20 | Scale |
| E15 | Promoted to B on 16 November (net 1 096.19) | base +101.54; housing +18.46; transport −13.85; CNSS −5.08; IPR −15.23; union −2.03 | +83.81 | Grade |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| B1 | E1 to E15 give the effects, the net pay and the causes above. | D3 to D10 |
| B2 | Over a mix of every kind of change, the effects of each agent add up to the difference of their net pay, and those of all agents, entries and exits to the difference of the totals. No item is « Sans cause trouvée ». | D4, D6 |
| B3 | The report of a month just submitted is the one computed just before. | D3, D15 |
| B4 | A month without a reference has no report and closes. | D1 |
| B5 | An anomaly refuses the closing; justified, the closing goes, and the saved report holds the justification. | D12, D14, D15 |
| B6 | A justification no longer counts once its anomaly changes; it is refused on a submitted month, on no anomaly, and when too short. | D12, D13 |
| B7 | After a rejection, the report is live again and the justifications are still there. | D12, D15 |
| B8 | Changing a file after the submission changes nothing in the saved report. | D15 |
| B9 | Two months that do not follow each other are compared; a later month as a reference is refused. | D2 |
| B10 | The text of the causes names no dependant, no reason of exit and no sanction. | D8 |
| B11 | The filters by unit, with those under it, by cause, by anomaly and by amount; the files hold the same rows. | D17, D18 |
| B12 | The number of queries is the same for 2 agents and for 20. | D19 |
| S1 | The tab lists the differences with their items and causes, the entries, the exits and the totals, and filters them. | D4 to D8, D17 |
| S2 | An anomaly is justified, corrected and withdrawn on screen; a refusal shows its reason. | D12 |
| S3 | « Soumettre la clôture » tells the anomalies left and cannot be confirmed. | D14 |

## 4. Access checks

| # | Check |
| --- | --- |
| P1 | Rémunération, its chef and the Direction RH read the report and its files. |
| P2 | Rémunération and its chef justify; the Direction RH gets `403`. |
| P3 | Every other profile, the Administrateur système and the Auditeur included, gets `403`; a visitor `401`. |
| P4 | Writing, correcting and withdrawing a justification each write an audit entry of the Paie module. |

## 5. Migration on existing data

On the scratch database: `migrate` leaves the saved payslips as they were; the report of a month closed before the
migration is computed; `migrate` again changes nothing. The demo commands run twice change nothing the second time.

## 6. Volume check **(asked)**

With 500 fictional agents, all of them with a difference: the report of the month in progress in 10 seconds, the
submission in 10, a saved report in 1, each file in 10. The database is deleted afterwards.

## 7. Browser walkthrough

On the scratch servers with the demo data, with no error in the console but the expected refusals:

1. As `demo.remuneration`, the month in progress: totals, an agent's items and causes, each filter, both files.
2. « Soumettre la clôture » is blocked by the anomaly. Justify it, then submit.
3. As `demo.chef-remuneration`, then `demo.direction`: read the report with its justification, and approve.
4. Compare two months that do not follow each other.
5. As `demo.auditeur`: `403` on the report and its files.
6. At 1280 pixels, in both themes: every column can be read. The PDF by eye.
