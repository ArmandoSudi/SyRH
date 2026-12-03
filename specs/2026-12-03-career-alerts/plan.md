# Career alerts — plan

Task groups for roadmap phase 4.2, one per kind, in this order **(asked)**:

1. contract end and probation end;
2. suspension end;
3. interim end;
4. retirement;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse `apps.alertes.registre`, the 4.1 data migration
pattern (`0018_type_alerte_enfant`), `apps.agents.alertes` for the calculators and labels, and
`durees.retraite_prevue` for retirement.

## 1. Contract end and probation end

1. Calculators `FIN_CONTRAT` (D7) and `FIN_PERIODE_ESSAI` (D6) in `apps/agents/alertes.py`:
   validated contracts with a due date within the horizon, of agents not exited before it (D2,
   D3); `FIN_CONTRAT` leaves out a contract followed the next day by a validated contract of the
   same agent.
2. Labels (D11); default groups (D4).
3. Data migration creating both types: 90/30 and 30/15 days.
4. Tests (validation K1, K2, the common checks C1 to C4).

## 2. Suspension end

1. Calculator `FIN_SUSPENSION` (D9): the last validated period of each chain without a
   validated reprise, its planned end within the horizon.
2. Label naming the suspension type; migration: 30/15 days.
3. Tests (validation K3, C1 to C4).

## 3. Interim end

1. Calculator `FIN_INTERIM` (D10): validated interims ending within the horizon.
2. Label naming the post; migration: 30/7 days.
3. Tests (validation K4, C1 to C4).

## 4. Retirement

1. Calculator `RETRAITE` (D8): agents in service, contracts and suspensions prefetched, the
   thresholds read once (`Seuils.au`), `retraite_prevue` per agent; dates past the run day kept
   so an overdue one goes past due; warning when a parameter is missing.
2. Label with the reason; migration: 365/180/90 days.
3. Tests (validation K5, K6, C1 to C4), with a query count check over 10 and 200 agents.

## 5. Demo data and the user guide

1. `create_demo_agents`: one deadline per kind within its lead times (a CDD ending, a probation
   ending, a suspension ending, an interim ending; retirement from the existing demo birth
   dates); it computes the alerts as in 4.1. `test_demo.py` updated.
2. User guide: the alert types list in the « Alertes » section; screenshots of the page with the
   career alerts and of the Référentiels « Alertes » tab.
3. Walkthrough on the scratch servers (validation section 4).

## 6. Wrap-up

1. Findings recorded in `requirements.md`.
2. Tick 4.2 in `specs/roadmap.md`; tech stack only if something changed.
3. Run the changelog skill. Merging into `main` stays the user's call.
