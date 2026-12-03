# Career alerts — requirements

Roadmap phase **4.2 Career alerts**: five more alert kinds for the engine of 4.1, the career
deadlines: end of probation, end of a fixed-term contract, retirement at 12, 6 and 3 months, end
of a suspension, end of an interim (`CAR-03`, `CAR-04`, `CAR-08`, `CAR-14`, `TRA-04`). Second
phase of Milestone 4 (Alerts). It adds calculators, alert types and labels; the engine, the run
journal, the « Alertes » page and the deployment units are unchanged.

Branch: `feature/career-alerts`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-03`: follow the probation period and alert before it ends;
  - `CAR-04`: follow fixed-term contracts and alert before they end;
  - `CAR-08`: record détachements and mises en disponibilité with their dates, alert before
    they end and record the reprise de service;
  - `CAR-14`: flag 12, 6 and 3 months ahead the agents who will reach 30 years of career or 65
    years of age;
  - `TRA-04`: notify the deadlines, among them end of probation, end of contract, end of
    internship, retirement and end of interim (notifications come in 4.4).
- **`missions.md`**: principle 6 (rules are parameters), principle 8 (nothing is deleted),
  principle 9 (least privilege); success criterion « upcoming deadlines are flagged before they
  happen, not discovered after ».
- **Already in place**:
  - the alert engine (4.1): `apps.alertes.registre.enregistrer(code, libelle=, groupes=)`, one
    `TypeAlerte` per kind created by a data migration, default groups linked after `migrate`
    (`apps.alertes.defauts`), stored alerts opened per lead time, past due, resolved when the
    deadline goes away; fixed query count per type;
  - `agents.Contrat`: `date_fin` (last day, included; required for a type with
    `duree_determinee`, CDD and stage) and `fin_periode_essai` (last day of probation, for a type
    with `periode_essai`); one agent's contracts never overlap;
  - `agents.Suspension`: `date_fin`, the planned last day; a renewal is a new period of the same
    type starting the next day (`renouvelle`); a `Reprise` closes the chain;
  - `agents.Interim`: `date_fin`, required, the last day written on the decision;
  - `agents.durees.retraite_prevue(agent, jour, seuils)`: the forecast last day in service and
    its reason (age or career), from prefetched contracts and suspensions (3.7);
  - validated rows only count (`VALIDEE`); `Agent.objects.sortis(jour)` lists exited agents.
- **Next phases**: 4.3 dependant alerts (the child reaching 25 already shipped in 4.1); 4.4
  notifications and emails.

## Scope

### In scope

1. **Five kinds**, each a calculator, a `TypeAlerte` created by migration, its default groups and
   its object label: end of probation, end of a fixed-term contract, retirement, end of a
   suspension, end of an interim **(asked)**.
2. **Demo data**: one deadline per kind within its lead times.
3. **User guide, roadmap, tech stack if anything changes, changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| The annuité (seniority anniversary) and other `TRA-04` deadlines | Later, if asked **(asked)** |
| Lead times in calendar months | Not done: days, like every type **(asked)** |
| Links from an alert to the Carrière card section | Not done: labels only **(asked)** |
| Notifications, "seen", emails | Phase 4.4 |
| Changes to the engine, the page or the deployment units | Not needed |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-03.

### Common rules

- **D1 — Reuse the engine as is.** Each kind registers with `enregistrer(code, libelle=,
  groupes=)` and ships a data migration creating its `TypeAlerte`, active, with its default lead
  times. The engine, its states and the page do not change.
- **D2 — Validated rows only.** A calculator reads validated rows (no operation, or a validated
  one); a pending or rejected entry raises no alert, and a pending change to a validated row
  does not move the deadline until it is validated.
- **D3 — Exited agents.** An agent with a validated exit whose last day in service is before the
  deadline gets no alert for it; the alerts already open resolve on the next run **(asked)**.
- **D4 — Default recipients.** Gestion de carrière, Chef de service — Gestion de carrière and
  Direction RH, for all five types; HR changes them per type in Référentiels **(asked)**.
- **D5 — Fixed cost.** Each calculator reads its rows in a bounded number of queries, whatever
  the number of agents (engine D13).

### The five kinds

- **D6 — End of probation (`FIN_PERIODE_ESSAI`).** « Fin de période d'essai », 30 and 15 days.
  The object is the `Contrat`, the due date its `fin_periode_essai`. A corrected date moves the
  deadline (engine D11).
- **D7 — End of a fixed-term contract (`FIN_CONTRAT`).** « Fin de contrat », 90 and 30 days. The
  object is the `Contrat` with a `date_fin` (CDD and stage), the due date its `date_fin`. No
  deadline when a validated contract of the same agent starts the next day (a renewal);
  recording that renewal resolves an open alert **(asked)**.
- **D8 — Retirement (`RETRAITE`).** « Départ à la retraite », 365, 180 and 90 days (12, 6 and 3
  months, `CAR-14`) **(asked)**. The object is the `Agent`, the due date the last day in service
  from `retraite_prevue` (the earlier of age and career, 3.7). A date that moves (a suspension
  not counted toward the career, a corrected birth date) resolves the old rows and opens new
  ones. Without the `AGE_RETRAITE` or `DUREE_CARRIERE` parameter the kind returns nothing and
  the run records a French warning. An overdue retirement (past its day, no exit) gives a past
  due alert, as the forecast's « En retard ».
- **D9 — End of a suspension (`FIN_SUSPENSION`).** « Fin de suspension », 30 and 15 days. Only
  the planned end of a chain's last validated period counts: a renewal moves the deadline (the
  old rows resolve, new ones open); a validated reprise resolves it **(asked)**. The object is
  the last `Suspension`, its label naming the type (mise en disponibilité, détachement).
- **D10 — End of an interim (`FIN_INTERIM`).** « Fin d'intérim », 30 and 7 days. The object is
  the `Interim`, the due date its `date_fin`; the agent is the one assuring the interim.

### Labels

- **D11 — The object's label on the page.** **(asked: labels only)** Each kind gives its object
  a readable label, for example:
  - « Contrat CDD du 01/02/2026 au 31/01/2027 — essai jusqu'au 30/04/2026 »;
  - « Contrat CDD du 01/02/2026 au 31/01/2027 »;
  - « Retraite : 65 ans » or « Retraite : 30 ans de carrière »;
  - « Mise en disponibilité du 01/03/2026 au 31/08/2026 »;
  - « Intérim de Chef de bureau Paie du 01/12/2026 au 31/12/2026 ».

## Findings

Recorded during implementation (2026-12-03).

- **An exit on or before the due date settles it** (D3): a validated exit whose last day in
  service falls on or before the deadline resolves the alert, not only an exit before the run
  day. An exit on a CDD's last day, or a retirement exit on the forecast day, closes the matter.
  An exit after the deadline leaves it open.
- **Past retirements are not raised late** (D8): the engine opens alerts only for deadlines from
  the run day onwards (4.1). An alert opened before the day goes past due; an overdue retirement
  never seen before (Uwimana in the demo, overdue on the first run) opens none: the « Retraites »
  page shows it as « En retard ».
- **Labels receive the due date** (D11): the registry passes the alert's due date to the label
  function. The retirement reason follows from it: the eve of a birthday is the age (the age wins
  a tie, retirement forecast D2), anything else the career. No forecast is recomputed per row.
- **Each kind loads its rows for the page in one query**: `enregistrer(..., objets=...)` gives
  the queryset (with the contract type, the suspension type, the post) and the page uses
  `GenericPrefetch` with them; the API's query count stays fixed.
- **Demo**: a recent hire on probation, ARPTC/0016/2026 Mutombo Kasa Ruth, hired 60 days before
  the first run, probation ending 20 days after it; Kabeya's current CDD ends 60 days after the
  first run; Mbuyi's interim ends 25 days after it; Ngalula's renewal now runs to the end of the
  current month (three months instead of twelve). A whole number in the demo's contract,
  assignment, classification and bank account lists is a day counted from today; a row whose
  first day is relative is created once. The demo has 16 agents.
- **Walkthrough** (scratch servers, 3 December 2026): as Gestion de carrière, the page listed
  one alert per career kind with its label and the type filter the five career types; a
  validated renewal of Kabeya's CDD and a validated reprise of Ngalula resolved their alerts on
  the run queued by `planifier_alertes` and executed by the worker; « Fin d'intérim » changed to
  45, 30, 7 days opened a 45-day alert for Mbuyi on the next run; Rémunération has no « Alertes »
  entry and is refused the page; dark theme and phone width read well.
- **Cost**: each career kind runs in a fixed number of queries, checked with 10 and 200 agents;
  retirement reuses the forecast's query (agents in service with their contracts, suspensions,
  assignments and exit prefetched).
