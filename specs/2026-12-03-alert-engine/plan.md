# Alert engine — plan

Task groups for roadmap phase 4.1, in this order:

1. the job stack;
2. alert types;
3. the engine and the run journal;
4. the first kind;
5. the API;
6. the screens;
7. deployment;
8. demo data and the user guide;
9. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse `dependants.py`, the generic key of
`PieceJointe`, the reference data `edition.py` path and screens, and `BaseModel`.

## 1. The job stack

1. Add `django-tasks` with `uv add`; check its version supports Django 6.1 and record it in the
   findings. `TASKS` setting: `DatabaseBackend` by default, `ImmediateBackend` when `TESTING`;
   its migrations applied (D1).
2. New app `apps.alertes` (models, tasks, registry, admin, API), in `INSTALLED_APPS`.
3. Smoke test: a task enqueued in tests runs immediately; `db_worker` starts locally and runs
   an enqueued task.

## 2. Alert types

1. `referentiels.TypeAlerte` (D5): code, label, `delais_jours` (array of positive integers, check
   constraints: not empty, each 1 to 730, distinct), `actif`, `groupes`; code fixed once alerts
   exist (`RegleFixeMixin`).
2. Written through `edition.py`, audited; added to the generic reference data screens with a
   lead-times editor and a groups picker (D19).
3. Refuse a code with no registered calculator (D6).
4. Tests: constraints, the fixed code, the unknown code, audit entries, access.

## 3. The engine and the run journal

1. `alertes.registre` (D8): `enregistrer(code, calculateur)`, `Echeance(agent, objet, date)`.
2. `alertes.Alerte` (D9, D11): fields, unique constraint (type, content type, object id, due
   date, lead time), state check, indexes on state and due date.
3. `alertes.ExecutionAlertes` (D15).
4. `moteur.calculer(jour)` (D10 to D13): advisory lock (D3), for each active type ask its
   calculator, open missing lead times in bulk, mark past due, resolve vanished or moved
   deadlines and those of inactive types; all in one transaction, the journal written apart so
   a failure is kept (D15).
5. The task `calculer_alertes(jour=None)` (D4) and the commands `planifier_alertes` (enqueue,
   D2) and `calculer_alertes --maintenant [--jour AAAA-MM-JJ]`.
6. Tests with a test-only calculator: first run, second run unchanged (D12), crossing a second
   lead time, a deadline first seen inside both lead times, past due, vanished, moved, type
   deactivated, failure rolled back and journalled then a clean next run, the lock (skipped
   run), a fixed query count with 10 and 100 deadlines (D13).

## 4. The first kind

1. Calculator `ENFANT_LIMITE_AGE` (D16) in `apps/agents/alertes.py`, built on `dependants.py`
   (extract a horizon query shared with `echeances_enfants` rather than duplicating it),
   registered from the agents app config.
2. Data migration creating the type with 90 and 30 days and its groups (D7).
3. Tests: a child at 100, 60, 20 days and past the limit; a validated end resolves the alert, a
   pending one does not; a corrected birth date moves it; an exited parent; the missing
   parameter warning; query count with `create_load_agents`-sized data.

## 5. The API

1. `/api/alertes/?type=&etat=` (D17, D18): the user's alerts by their groups, soonest first,
   paginated, the object's label and the agent's link, in a fixed number of queries.
2. `/api/alertes/derniere-execution/`: the last run, its state and counts; the error text for
   administrators only.
3. `/api/me` exposes whether the user receives any alert type, for the menu.
4. Tests: filtering by groups, state filter and the 90-day window, order, `401` / `403`, error
   text hidden, query count.

## 6. The screens

1. `features/alertes`: `api/alertes.ts`, `AlertesView.vue` at `/alertes` (filters, table with
   days left and lead-time tag, « Dernier calcul le … » line), the « Alertes » menu entry for
   recipients (D17, D18).
2. `TypeAlerte` in the reference data screens: lead-times chips, groups multiselect.
3. Vitest tests; light and dark themes, phone width.

## 7. Deployment

1. `deploy/syrh-worker.service` (`db_worker`, restart on failure), `deploy/syrh-alertes.service`
   (oneshot `planifier_alertes`) and `deploy/syrh-alertes.timer` (06:00, `Persistent=true`)
   (D1, D2).
2. The deploy script installs and enables them; `docs/deployment.md`: the units, how to read the
   last run, how to rerun a day by hand.
3. Local scratch servers: a `worker-scratch` launch entry running `db_worker`.

## 8. Demo data and the user guide

1. `create_demo_agents`: a child reaching 25 within 30 days and one within 90 days; the demo
   runs `calculer_alertes --maintenant` at the end.
2. User guide: « Alertes » (the page, what a lead time is, editing an alert type) with
   screenshots; rebuild `user-guide.html`.

## 9. Wrap-up

1. Tick 4.1 in [`roadmap.md`](../roadmap.md); in [`tech-stack.md`](../tech-stack.md) add the job
   stack to the overview and the `alertes` app to the layout and backend notes, and remove
   « Background jobs and scheduled alerts » from the decisions not yet taken.
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
