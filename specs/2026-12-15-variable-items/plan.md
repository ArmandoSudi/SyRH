# Variable items intake — plan

Task groups for roadmap phase 6.9, in this order **(asked)**:

1. the monthly statement read into pay;
2. overtime;
3. interims and deductions by decision;
4. the API, « Paie › Calcul » and « Paie › Périodes »;
5. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its tests
passing and is committed on its own.

## 1. The monthly statement

1. `apps/paie/variables.py`: the month's source (validated, provisional, before the first statement), the
   absences and the minutes per agent from the frozen lines or from today's records, and the corrections,
   each read once (D1 to D3, D5, D6).
2. `prestation.py` takes its absences from it. The cases of 6.4 to 6.8 keep their figures.
3. `periodes.py`: the closing waits for the statement, in `soumettre()` and `verifier_cloture()` (D4, D5).
   Not in `verifier_modifiable()`: the other writes of the month do not wait.
4. Tests: cases V17 to V20 of [`validation.md`](validation.md), the three sources, the closing at each
   step. The existing closing tests get a validated statement.

## 2. Overtime

1. `heures_jour_paie`: the parameter, its bounds, its migration and its value; the frontend list (D8).
2. The hourly rate, the lines per band and the gross total (D9, D10, D22); the agents with hours and no day
   in service (D7).
3. Tests: cases V1 to V4 first, then the gaps (D23).

## 3. Interims and deductions by decision

1. Interims: the days, the amount per period, the gross total (D11 to D14).
2. The role « Retenue sur décision » and its item, by migration (D19).
3. The deductions, their limit and the net pay (D15 to D18).
4. Tests: cases V5 to V16 first, then the gaps, the net pay never below zero, and the query count.

## 4. API and screens

1. `/api/paie/calcul/`: the source, the new amounts, the totals, the corrections, and the detail without
   anything of the sanction (D6, D7, D20, D24, D25).
2. `/api/paie/periodes/`: why the closing cannot be submitted (D26).
3. « Calcul »: the message, the column, the totals, the detail; the note under the filters no longer says
   that overtime and interims are missing. « Périodes »: the reason and the link.
4. Tests: the figures, the three messages, the confidentiality.

## 5. Demo data, guide and wrap-up

1. Demo data for the current month: overtime in two bands, an interim over part of the month, and a
   deduction by decision; a validated statement for an earlier month. Each command still changes nothing
   the second time.
2. User guide: « Calcul », the order statement then closing, the new parameter; screenshots.
3. `docs/questions-ouvertes.md`: `Q52` to `Q55`, and the state of `Q46`.
4. `roadmap.md`: tick 6.9; say in 6.14 that it pays the corrections of the statements; add **6.21 Typed items
   and bonuses**, before 6.10, with what this phase leaves out.
5. `tech-stack.md`: `variables.py` and the closing rule. `missions.md`: the hourly rate, as a working rule
   until `Q52`.
6. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
7. Run every check of [`validation.md`](validation.md).
