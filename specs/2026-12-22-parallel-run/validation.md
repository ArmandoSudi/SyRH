# Parallel run — validation

How to know phase 6.18 is done and `feature/parallel-run` can be merged. All parts must pass **(asked)**: quality gates,
the worked cases, automated tests for every acceptance criterion, the access checks, the migration on existing data,
the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

The run starts in November 2026. SyRH pays agent A: base salary 1 210.00, seniority 80.00, CNSS 60.50. The other items
are the same on both sides.

| # | Case | Expected |
| --- | --- | --- |
| K1 | The official file gives A the same amounts | A identical, nothing to explain |
| K2 | Official CNSS 60.51, net 0.01 lower | One difference on the CNSS, 0.01; the net follows, not to be explained |
| K3 | Official seniority 0, « Autres gains » 80.00, same net | Two differences, −80.00 and +80.00, though the net is the same |
| K4 | A's net typed 10.00 too high | The file refused, on A's net cell, with what the items give |
| K5 | B paid by the official payroll, not by SyRH; C the other way round | One difference each, « absent de SyRH », « absent de la paie officielle » |
| K6 | K2 explained « Arrondi », then the file imported again with 60.52 | To be explained again |
| K7 | The same seniority rule differs for 40 agents | One explanation written for the 40 |
| K8 | November and December closed, compared, all explained | The switch can be submitted; approved, January is paid by SyRH |
| K9 | As K8, one difference of December left | Refused, naming December and the number left |
| K10 | November and January complete, December without official figures | Refused: the two months must follow each other |
| K11 | After the switch, a promotion of A entered late, from December | January: no adjustment paid, a notice with the agent, December and the amount |
| K12 | After the switch, the same from January, entered in February | February pays the adjustment of January, as in 6.14 |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Without a run, transfers, emails, adjustments and payslips are what they were | D1 |
| A2 | A run starts only on a month not closed, once; it is cancelled only before its first closing | D1, D2 |
| A3 | A month of the run is refused a transfer order and an email sending, before and after the switch | D4 |
| A4 | Its payslips carry the mark, and its returns the notice; the next months' do not | D5 |
| A5 | The template lists the month's agents and items, and no figure of SyRH | D6 |
| A6 | A file with several errors reports them all and saves nothing | D7, D8 |
| A7 | The comparison is the same live and once closed, when nothing changed | D10 |
| A8 | The differences of an agent's items add up to the difference of the net | D11 |
| A9 | An explanation lapses when either amount changes, and only then | D16 |
| A10 | Imports and explanations are refused while the switch is in the circuit and after it; open again if rejected | D9, D16, D18 |
| A11 | The PDF and the Excel give the figures and the explanations of the screen | D13 |
| A12 | The pending CNSS, the loans and the school bonus go on after the switch | D21 |
| A13 | The audit log records the start, the cancellation, the imports, the explanations and the switch | D23 |
| A14 | The number of queries does not grow with the agents | D24 |

## 4. Access checks

| Profile | Read | Start, cancel, import, explain | Submit the switch | Approve the switch |
| --- | --- | --- | --- | --- |
| Rémunération | Yes | Yes | Yes | No |
| Chef de service — Rémunération | Yes | Yes | Yes | Validates, not its own |
| Direction RH | Yes | 403 | 403 | Approves |
| Administrateur système, Auditeur, other profiles | 403 | 403 | 403 | 403 |

## 5. Migration on existing data

Demo data made by `main`, `create_demo_envois` included, then `migrate` on the branch: the payslips, transfer orders and
sendings are unchanged, no run exists, a transfer order can still be made. A second `migrate` changes nothing; the demo
commands run twice change nothing the second time.

## 6. Volume check **(asked)**

500 fictional agents and two closed months in a run: the import takes under 10 seconds, the comparison of a closed month
under 2, the live one no more than 2 seconds above « Calcul », an explanation for 500 agents under 5, each file under 10.
The database is deleted afterwards.

## 7. Browser walkthrough

1. As Rémunération: start the run, download the template, import a file with errors then the right one, compare,
   explain one difference, then several together, download the PDF and the Excel.
2. « Virements » and « Périodes » of a month of the run: the refusals and the mark; a payslip opened.
3. Submit the switch, first refused, then complete; validate as the chef, approve as the Direction RH.
4. The next month: the transfer order and the emails are open; the notice of a late change to a month of the run.
5. As the Direction RH: reading, no button. As the Auditeur: nothing.
6. At 1280 and 390 px, in both themes.
