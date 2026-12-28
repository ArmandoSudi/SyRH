# Pay period — plan

Task groups for roadmap phase 6.3, in this order **(asked)**:

1. the model, its states and the closing rules;
2. the API, the admin and the roles;
3. the « Paie › Périodes » tab;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. Model, states and closing

1. `validations`: the kind `CLOTURE_PAIE`, among those without an agent and those submitted from
   their own page; its migration, and its approval rule, on (D5).
2. `PeriodePaie` (month, start of the work with its author) and `CloturePaie` (period, operation,
   `remplace`), audited, never deleted, with their database constraints: first day of the month,
   one period per month, one closing not replaced per period (D1, D2, D6).
3. `apps/paie/periodes.py`: `ouvrir()`, `demarrer()`, `soumettre()` and `verifier_modifiable()`,
   each in a transaction with a lock, French messages (D3, D4, D7, D9). The state is computed for
   one period and for a list without a query per row.
4. The closing's checks registered with the circuit in `apps/paie/apps.py` (D7).
5. Saving or deleting a closed period is refused by the model itself (D8).
6. Tests (`paie/test_periodes.py`), including two submissions at the same time.

## 2. API, admin and roles

1. `/api/paie/periodes/`: list and detail with the state, the closing and its decisions; create a
   month; actions `demarrer` and `soumettre` (D10).
2. `validations`: the operation gives its month for this kind; the list keeps its number of
   queries (D11, D13).
3. Permissions in `accounts/roles.py` (D12).
4. Admin pages, read-only.
5. Tests: access by profile, the refusals under their field, the audit, the circuit from
   submission to closing, through « Validations ».

## 3. The tab

1. `features/paie`: the API client and the « Périodes » tab, first of the page (D10).
2. The list and a month's detail; « Ouvrir un mois », which proposes the next month and lets the
   first one be chosen; « Démarrer le traitement »; « Soumettre la clôture » with its
   confirmation. Server messages shown where the action was made.
3. `features/validations`: the closing's month and its link (D11).
4. Tests: the states, the buttons by permission and by state, the errors, the link.

## 4. Demo data, guide and wrap-up

1. Link `demo.remuneration` and `demo.chef-remuneration` to demo agents of the service
   Rémunération (`create_demo_users`, `create_demo_agents`): they have none today, so the circuit
   refuses their submissions.
2. `create_demo_periodes`: two closed months, then one in progress, through the real circuit;
   run twice, it changes nothing.
3. User guide: a « Périodes » part in the Pay section, with screenshots numbered after the last
   one; the closing added to the part on validations.
4. `roadmap.md`: tick 6.3. `tech-stack.md`: the period, its states and `verifier_modifiable()`.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md).
