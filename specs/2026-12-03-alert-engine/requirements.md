# Alert engine — requirements

Roadmap phase **4.1 Alert engine**: a scheduled job that computes upcoming deadlines and stores
them as alerts, proven end to end with one kind, a child reaching 25 (`ADM-16`, `TRA-04`). First
phase of Milestone 4 (Alerts). It builds the engine, its schedule and a read-only page;
notifications (in-app list with "seen", emails) come in 4.4.

Branch: `feature/alert-engine`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `TRA-04`: notify in the application and by email the deadlines: end of probation, end of
    contract, end of internship, annuité, retirement, a child's age limit, end of interim,
    expired voucher;
  - `ADM-16`: alert before a child reaches 25 completed years, when it stops being a dependant;
  - `CAR-03`, `CAR-04`, `CAR-08`, `CAR-14`: the career deadlines of phase 4.2.
- **`docs/questions-ouvertes.md`**:
  - `Q34` and `Q18`: whether the alert lead times are parameters was left open; this phase makes
    them reference data (D5);
  - `Q1` (answered): 25 completed years, no extension.
- **`missions.md`**: principle 6 (rules are parameters), principle 8 (nothing is deleted),
  principle 9 (least privilege); success criterion « upcoming deadlines are flagged before they
  happen, not discovered after ».
- **`tech-stack.md`**: « Background jobs and scheduled alerts » is a decision not yet taken,
  for this phase (D1).
- **Already in place**:
  - `apps/agents/dependants.py`: `limite_au()`, `date_limite()` and `echeances_enfants(jour,
    jours)`, the children in force reaching the limit within a number of days;
  - the dashboard card « Enfants atteignant 25 ans » (`EcheancesEnfantsCard.vue`) reads it live;
  - general parameter `AGE_LIMITE_ENFANT` (25);
  - production runs gunicorn under the systemd unit `syrh` (`docs/deployment.md`);
  - Django 6.1, whose Tasks framework (`django.tasks`) defines tasks but ships no database
    backend, no worker and no periodic scheduler;
  - the generic reference data screens (1.9) and their `edition.py` write path.
- **Next phases**: 4.2 career alerts and 4.3 dependant alerts register further kinds; 4.4 adds
  the notification list, "seen" per user and emails through the same worker.

## Scope

### In scope

1. **The background job stack**: Django Tasks with the `django-tasks` database backend and its
   worker; a systemd timer that enqueues the daily run.
2. **Alert types** (`TypeAlerte`): reference data with lead times and recipient groups.
3. **The engine**: a registry of deadline calculators and one task that turns deadlines into
   stored alerts, idempotent, closing alerts whose deadline vanished.
4. **The run journal**: every run recorded with its outcome, counts and error.
5. **The first kind**: a child reaching the age limit.
6. **A read-only « Alertes » page** and the `TypeAlerte` editing in the reference data screens.
7. **Deployment units, demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Career alerts (probation, contract, retirement, suspension, interim) | Phase 4.2 |
| Other dependant alerts | Phase 4.3 |
| In-app notification list, "seen" / "handled" per user | Phase 4.4 **(asked)** |
| Emails | Phase 4.4 |
| Replacing the dashboard card « Enfants atteignant 25 ans » | Kept as is; revisited in 4.4 |
| Celery, Redis or a third-party scheduler | Not used **(asked)** |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-03.

### The job stack

- **D1 — Django Tasks with a database worker.** **(asked)** Tasks are defined with
  `django.tasks.task`; the backend is `django-tasks`'s `DatabaseBackend` (queue in PostgreSQL,
  no broker), executed by its `db_worker` command under a systemd unit `syrh-worker`. Tests use
  the `ImmediateBackend`. The same worker will carry the emails of 4.4.
- **D2 — A timer enqueues, the worker runs.** **(asked)** A management command
  `planifier_alertes` only enqueues the `calculer_alertes` task; a systemd timer
  `syrh-alertes.timer` runs it every day at 06:00 (Africa/Kinshasa), `Persistent=true` so a day
  missed while the server was off runs at boot. `calculer_alertes --maintenant` runs the
  computation synchronously, for development and recovery.
- **D3 — One run at a time.** A run takes a PostgreSQL advisory lock; a second run started
  while one is in progress records itself as skipped and stops.
- **D4 — The day of a run.** A run computes for today's date in `TIME_ZONE`; the task accepts
  an explicit day for tests and recovery.

### Alert types

- **D5 — `referentiels.TypeAlerte`.** **(asked)** Code (unique, fixed once used), label, lead
  times as a list of whole days (each 1 to 730, distinct, at least one), active flag, recipient
  groups (many-to-many to `auth.Group`). Edited by administrators through the reference data
  screens and audited like every reference table. Lead times are not dated: a change applies
  from the next run.
- **D6 — A type needs a calculator.** A type's code must match a calculator registered in code;
  the API refuses another code in French. Each registered kind ships a data migration creating
  its type, active, with its default lead times and groups.
- **D7 — The first type.** `ENFANT_LIMITE_AGE`, « Enfant atteignant la limite d'âge », lead
  times 90 and 30 days, groups Administration du personnel and Direction RH **(asked: groups;
  lead times are a default HR can change)**.

### The engine

- **D8 — The registry.** `apps.alertes.registre` maps a type code to a calculator
  `(jour, horizon_jours) -> iterable[Echeance]`, where an `Echeance` is the agent, the object it
  concerns (any model) and the due date. The engine asks each active type for the deadlines
  within its largest lead time.
- **D9 — Stored alerts.** **(asked)** `alertes.Alerte`: type, agent, the object (generic key,
  as `PieceJointe`), due date, the lead time reached (days), state, opened at, closed at, the
  run that opened and the run that closed it. One row per type, object, due date and lead time
  (unique constraint): crossing 90 then 30 days gives two rows, the base of two notifications
  in 4.4.
- **D10 — When a lead time is reached.** On a run, for each deadline, every lead time `d` with
  `due date - jour <= d` that has no row yet gets one, state `ouverte`. A deadline found for the
  first time at 20 days opens the 90-day and 30-day rows together.
- **D11 — Lifecycle.** **(asked)** States `ouverte`, `echue`, `resolue`:
  - `echue` once the due date is past (`due date < jour`);
  - `resolue` when the calculator no longer returns the deadline (child's end validated, agent
    exited, birth date corrected, type deactivated), with the closing date and run;
  - a due date that moves (birth date corrected) resolves the old rows and opens new ones;
  - rows are never deleted (principle 8).
- **D12 — Idempotent.** Running twice on the same day creates, changes and closes nothing the
  second time.
- **D13 — Fixed cost.** A run's query count depends on the number of types, not on the number
  of agents or alerts (bulk reads and writes).
- **D14 — Not audited row by row.** Alerts are derived data written by the system; the run
  journal is their trace. `TypeAlerte` changes are audited.

### The run journal

- **D15 — `alertes.ExecutionAlertes`.** Day computed, started at, finished at, state
  (`en_cours`, `reussie`, `echouee`, `ignoree` for a run skipped by the lock), counts (opened,
  past due, resolved) per type, and the error text when it failed. A failed run rolls back its
  alert writes, records its error and leaves the next run unaffected.

### The first kind

- **D16 — A child reaching the age limit.** Its calculator reuses `dependants.py`: the children
  in force (validated, without a validated end) whose `date_limite()` falls within the horizon;
  the object is the `Enfant`, the agent its parent, the due date the day it reaches the limit.
  Without the `AGE_LIMITE_ENFANT` parameter it returns nothing and the run journal records a
  French warning.

### The page and access

- **D17 — « Alertes » page.** **(asked)** At `/alertes`, a menu entry « Alertes »: open alerts
  (`ouverte`) soonest first, each with its type, agent (link to the fiche), the object (« Enfant
  : … »), due date, days left and lead time reached; filters by type and state (past due and
  resolved on demand, last 90 days); a line « Dernier calcul le … » with its state, red when the
  last run failed. Read only.
- **D18 — Who reads alerts.** **(asked)** A user reads the alerts of the types whose groups they
  belong to; the menu entry shows only for users in at least one recipient group. Anonymous gets
  `401`; a user in no recipient group `403`. The run line shows to the same users; the error
  text only to administrators.
- **D19 — Who edits types.** Whoever edits the other reference tables edits `TypeAlerte`, in
  the reference data screens; editing a type does not give access to its alerts.

## Findings

Recorded during implementation (2026-12-03).

- **`django-tasks-db`, not `django-tasks`** (D1): since 0.12 the `django-tasks` package is only a
  backport of `django.tasks` for Django before 6.0; the database backend and `db_worker` moved
  to `django-tasks-db` (0.13). Its classifiers stop at Django 6.0, but it runs on Django 6.1.3:
  a task queued from a shell was picked up and run by `db_worker`, locally and on the scratch
  servers. Settings: `django_tasks_db` in `INSTALLED_APPS`, `TASKS` with
  `django_tasks_db.DatabaseBackend`, and Django's own `ImmediateBackend` under tests.
- **No creation through the API** (D6): rather than refusing an unknown code, the types endpoint
  offers no creation at all (list and correct only, as the approval rules); no profile holds
  `add_typealerte`. A type comes only with the migration that registers its calculator, and its
  code is read-only. The engine warns about, and resolves the alerts of, a type left without a
  calculator.
- **The chef de service also receives the child alerts** (D7): the migration names Administration
  du personnel, its chef de service and the Direction RH. A chef de service opens the same modules
  as their service, so leaving them out would have hidden the alerts their staff see.
- **Default groups are linked after `migrate`** (D6, D7): on a new database the profile groups do
  not exist while migrations run; `sync_groups()` creates them afterwards, audited. Creating them
  from the type's migration left three groups without their audit entry. The migration creates
  the type only; the calculator names its default groups (`enregistrer(..., groupes=...)`) and a
  post_migrate step links them, audited with no author, to a type whose groups were never set,
  so groups an administrator removed are not put back.
- **The birthday itself** (D16): `echeances_enfants` (the dashboard card) leaves out a child
  reaching 25 today, since it is no longer in force that day. The engine would then have resolved
  the alert on its due day. The shared query `dependants.enfants_atteignant` includes the day;
  the dashboard keeps its rule on top of it.
- **The administrator reads the error beside the alert types** (D18): the Administrateur système
  is in no recipient group, so the alerts page refuses them and the error was out of their reach.
  The last run is also served to the Référentiels readers, and the « Alertes » tab of Référentiels
  shows the same « Dernier calcul » line; the error text stays for administrators only.
- **A removed lead time keeps its open alerts** (D11): when HR removes a lead time, the alerts it
  already opened stay open until their deadline passes or goes away (seen on the walkthrough:
  after 90, 30 became 120, 60, 30, David kept his 90-day alert beside the new 120 and 60-day ones).
- **The run command has no `--maintenant` flag** (D2): `calculer_alertes` always runs at once and
  `planifier_alertes` queues; both take `--jour`.
- **Cost** (D13, R2): 500 agents with 1,000 children, a fifth within the horizon: 0.04 s and 12
  queries for the first run, 10 for the second; the query count is the same with 10 and 200
  children.
- **Phone width**: the alerts table did not fit a 375 px screen; each alert stacks as a card
  there, with the lead time labelled.
- **The systemd units were not run here**: `systemd-analyze` is not available on the development
  Mac, so `syrh-worker.service`, `syrh-alertes.service` and `syrh-alertes.timer` are checked on
  the next `update.sh` on the test server (`systemctl list-timers syrh-alertes.timer`).
