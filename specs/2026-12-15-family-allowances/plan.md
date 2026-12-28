# Family allowances and school bonus — plan

Task groups for roadmap phase 6.7, in this order **(asked)**:

1. the family allowances in the calculation;
2. the school bonus and its month;
3. the API and the « Paie › Calcul » tab;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The family allowances

1. `agents`: the dependants of many agents in a fixed number of queries, with the rule of
   `enfants_a_charge()` and `conjoint_a_charge()` unchanged; the age limit read once (D2, D14).
2. `paie/prestation.py`: the day the family is counted, the children and the wife, the allowance of
   each period, and the gross total (D1, D3 to D5, D10, D11).
3. Tests: cases F1 to F9 of [`validation.md`](validation.md) first, then the missing scale and the
   query count. The cases of 6.4 to 6.6 keep their figures.

## 2. The school bonus and its month

1. `paie.VersementScolarite`, its migration and its rights (D9, D14).
2. `paie/periodes.py`: set the month and take it off, under the month's lock, with their refusals
   (D6); the endpoints beside those that open and start a month.
3. The calculation (D7, D8, D11), with cases E1 to E6.
4. « Paie › Périodes »: the mark, the button and its confirmation (D13).
5. Tests: the refusals (second month of the year, month not started, submitted or closed), the
   access, the audit entries.

## 3. API and tab

1. `/api/paie/calcul/`: the allowances and the school bonus, per agent and in the totals; the family
   and its day in the detail.
2. « Calcul »: the column, the totals and the detail (D12).
3. Tests: the figures, an agent without a dependant, the month with and without the school bonus.

## 4. Demo data, guide and wrap-up

1. Demo data: an agent with seven children, and the cases the demo agents do not hold yet.
2. User guide: the allowances and the bonus in « Calcul », the month of the bonus in « Périodes », the
   parameter; screenshots.
3. `docs/questions-ouvertes.md`: what SyRH does for `Q40`, and `Q49`.
4. `roadmap.md`: tick 6.7. `tech-stack.md`: the calculation and the new model.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
