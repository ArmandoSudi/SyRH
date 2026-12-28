# Deductions — plan

Task groups for roadmap phase 6.8, in this order **(asked)**:

1. the CNSS number;
2. the deductions, the employer shares and the net pay;
3. the API and the « Paie › Calcul » tab;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The CNSS number

1. `agents.AffiliationCNSS`, its rules, its migration and its rights (D1, D2).
2. Its administration page, beside the bank accounts.
3. Tests: format, one per agent, one agent per number, the dates, never deleted, audit, access.

## 2. The calculation

1. `paie/prestation.py`: the base, read once per month; CNSS, IPR, « Taux × base » items; employer
   shares; total of deductions and net pay (D3 to D13).
2. Tests: cases N1 to N14 of [`validation.md`](validation.md) first, then the gaps and the query
   count. The cases of 6.4 to 6.7 keep their figures.

## 3. API and tab

1. `/api/paie/calcul/`: the deductions, the net pay, the employer shares and the pending affiliations,
   per agent, in the totals and in the detail.
2. « Calcul »: the columns, the totals, the filter and the detail (D14, D15).
3. Tests: the figures, an agent whose affiliation is pending, an employer share without a rate.

## 4. Demo data, guide and wrap-up

1. Demo data: affiliations for the demo agents but one; the IPR brackets are there already.
2. User guide: the deductions and the net pay in « Calcul », the CNSS number; screenshots.
3. `docs/questions-ouvertes.md`: what SyRH does for `Q45`, then `Q50` and `Q51`.
4. `roadmap.md`: tick 6.8 and move the catch-up to 6.10. `tech-stack.md`: the calculation and the model.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
