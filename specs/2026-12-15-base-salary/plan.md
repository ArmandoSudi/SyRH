# Base salary and prestation — plan

Task groups for roadmap phase 6.4, in this order **(asked)**:

1. the calculation;
2. the API and the roles;
3. the « Paie › Calcul » tab;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The calculation

1. `RoleRubrique.TRANSPORT` with its amount per grade, the schema migration, then the data migration
   for TRA (D10). Check the existing screens and tests that list the roles.
2. `agents/service.py`: the days in service of many agents over a month, from the validated
   contracts, suspensions, reprises and exits, with a fixed number of queries (D1, D15). A test
   compares it with `Agent.statut_au()` on every day of a month.
3. `agents/jours_paie.py`: make its counting rule usable for an agent's own days in service, without
   changing the monthly statement (D5).
4. `paie/prestation.py`: `calculer(mois, agents=None)` gives, for each agent, the periods, days,
   amounts, absences and problems (D3 to D9). It reads the scales in one go, with the same result as
   `valeur_au()`, and writes nothing.
5. Tests (`paie/test_prestation.py`): the hand-worked cases of
   [`validation.md`](validation.md) first, then the problems, the rounding and the query count.

## 2. API and roles

1. `/api/paie/calcul/?mois=YYYY-MM`: the rows, the totals and the number of problems;
   `/api/paie/calcul/<agent>/?mois=`: one agent's detail. Amounts as strings with two decimals.
   Unknown month `404`; closed month refused with its message (D13).
2. The right `paie.view_calcul` in `accounts/roles.py` (D14).
3. Tests: access by profile, the refusals, the number of queries with few and many agents.

## 3. The tab

1. `features/paie`: the API client and the « Calcul » tab (D11, D12).
2. The month's choice, the table with its totals, the search and the problem filter; the agent's
   detail. Loading, empty and error states.
3. Tests: the rows and totals, the filter, the detail, a month without figures, the rights.

## 4. Demo data, guide and wrap-up

1. Demo data for the month in progress: an unjustified absence, a hire, an exit and a change of
   grade, reusing what `create_demo_agents` already holds where it can; run twice, it changes
   nothing.
2. User guide: a « Calcul » part in the Pay section, with a worked example and screenshots numbered
   after the last one.
3. `docs/questions-ouvertes.md`: the points to confirm that have no number yet.
4. `roadmap.md`: tick 6.4. `tech-stack.md`: `calculer()`, the days in service, the new role.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
