# Housing and transport — plan

Task groups for roadmap phase 6.6, in this order **(asked)**:

1. the calculation and the migration;
2. the API and the « Paie › Calcul » tab;
3. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The calculation

1. `RoleRubrique.LOGEMENT` with its amount per grade, the schema migration, then the data migration
   for LOG (D4), like `0007_transport_calcule`. Check the screens and tests that list the roles.
2. `paie/prestation.py`: each period holds the housing amount and the days without transport, and
   gives the housing, the transport paid and the transport withheld (D1, D6, D8). The days are
   spread over the periods after those of unjustified absence, within the days due (D7).
3. Tests in `paie/test_prestation.py`: the worked cases of [`validation.md`](validation.md) first,
   then the missing amounts, the migration and the query count. The cases of 6.4 and 6.5 keep their
   figures.

## 2. API and tab

1. `/api/paie/calcul/`: the housing and the transport withheld, per agent, in the totals and in each
   period of the detail.
2. « Calcul »: the columns and the detail of D10 and D11; the « Logement » role in the list of roles
   of « Rubriques ».
3. Tests: the figures and access of the API, the columns, the detail with and without sickness.

## 3. Demo data, guide and wrap-up

1. Demo data: the demo agents already hold a sick leave and a maternity leave in the month; add only
   what is missing.
2. User guide: housing and transport in « Calcul »; the screenshots redone.
3. `docs/questions-ouvertes.md`: what SyRH does for `Q8`, and `Q48`.
4. `roadmap.md`: tick 6.6. `tech-stack.md`: the calculation.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
