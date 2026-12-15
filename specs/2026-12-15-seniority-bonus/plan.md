# Seniority bonus — plan

Task groups for roadmap phase 6.5, in this order **(asked)**:

1. the calculation;
2. the API and the « Paie › Calcul » tab;
3. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. No migration is expected: the item, its role and its
scale exist.

## 1. The calculation

1. `paie/prestation.py`: the agents are read with what `anciennete_au()` needs (contracts,
   suspensions with their type and reprise, exit), in a fixed number of queries (D2, D10).
2. The seniority role joins the amounts read, for agents with at least one completed year (D4, D8).
   Each period holds the amount per year and the years, and gives its bonus; the agent's month gives
   the bonus and the gross total (D3, D5, D7).
3. Tests in `paie/test_prestation.py`: the worked cases of [`validation.md`](validation.md) first,
   then the missing amounts, the absence and the query count. Cases C1 to C14 of 6.4 keep their
   figures.

## 2. API and tab

1. `/api/paie/calcul/`: the bonus and the gross total, per agent and in the totals; the detail adds
   the years, and the amount per year of each period.
2. « Calcul »: two columns and two totals; the line in the detail; the note on the gross total (D7,
   D9). The table stays readable at laptop width.
3. Tests: the API's figures and access, the columns, the detail with and without a completed year.

## 3. Demo data, guide and wrap-up

1. Demo data: check that the demo agents cover an anniversary in the month, a split month and less
   than one year; add to `create_demo_calcul` only what is missing.
2. User guide: the bonus in « Calcul », the worked example and its screenshots redone.
3. `docs/questions-ouvertes.md`: `Q47`.
4. `roadmap.md`: tick 6.5. `tech-stack.md`: the calculation.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
