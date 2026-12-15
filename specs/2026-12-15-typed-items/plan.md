# Typed items and bonuses — plan

Task groups for roadmap phase 6.21: the calculation first, then the screens **(asked)**:

1. items per grade and « Taux × base » items;
2. typed items and their lock;
3. the API, « Éléments du mois » and « Calcul »;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its tests
passing and is committed on its own.

## 1. Items per grade and « Taux × base » items

1. `apps/paie/elements.py`: one line type for every added item (item, days or quantity, base, rate, amount), and
   the items per grade, by day and grade (D3 to D7). It shares the day rule of `carriere.py`.
2. `cotisations.py`: the « Taux × base » gains and benefits, and the two meanings of « Total brut » (D8 to D11).
3. `prestation.py`: the gross total, the benefits, the deductions, the employer shares and the net pay (D1);
   the net below zero (D23); the gaps (D24).
4. Tests: cases G1 to G7 and R1 to R7 of [`validation.md`](validation.md) first, then the gaps, the query
   count and the cases of 6.4 to 6.9 unchanged.

## 2. Typed items

1. `ElementPaie` (D12, D13) with its database checks, its migration and its audit; the items keep their rules
   once used (D20).
2. `elements.py`: `enregistrer()` for one or several agents, `corriger()` and `retirer()`, each through
   `verifier_modifiable()` (D15 to D18).
3. The calculation: the typed lines, an item closed since, the agents with no day in service (D14, D24, D25).
4. Tests: cases T1 to T8, every refusal, the lock at each state of the month, all or none.

## 3. API and screens

1. The right and its groups (D29). `/api/paie/elements/`: list, add for several agents, correct, remove, totals
   per item.
2. `/api/paie/calcul/`: the added items in the rows, the totals and the detail; the agents of D25.
3. « Éléments du mois » (D26), with its form for several agents.
4. « Calcul »: « Variables », « Avantages », « Retenues », the totals and the detail (D27, D28). « Rubriques »: the
   note on « Imposable » and « Cotisable » (D21).
5. Tests: access for every profile, the refusals shown on their field, the totals.

## 4. Demo data, guide and wrap-up

1. Demo data in the current month: an item per grade, a rate gain, a typed amount and a typed quantity, and an
   advance. Running the command twice changes nothing.
2. User guide: « Éléments du mois », a bonus for one month (D7), « Calcul »; screenshots.
3. `docs/questions-ouvertes.md`: `Q56`, `Q57`, and the state of `Q55`.
4. `roadmap.md`: tick 6.21; say in 6.15 that a single advance can already be typed; give the distinction bonuses
   their own line, after `Q55`. `tech-stack.md`: `elements.py`.
5. `docs/matrice-roles.md`: the new right.
6. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
7. Run every check of [`validation.md`](validation.md).
