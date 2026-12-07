# Annual leave — requirements

Roadmap phase **5.3 Annual leave**: entitlement, days taken and balance of the congé annuel
(`ADM-04`). Third phase of Milestone 5 (Administration du personnel); it builds on the absence
types (5.1) and the absences (5.2).

Branch: `feature/annual-leave`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-04`: « Gérer les droits à congé annuel : acquisition, prise, solde, report, planning
    par service »;
  - `REP-04`: the data import brings the leave balances at go-live (a later phase);
  - `CAR-17`: the final settlement pays the untaken leave (Milestone 6, Rémunération).
- **Open questions**, table of operations: a congé annuel is entered by Administration du
  personnel and validated by the Chef de service; the Direction RH approves it only « hors
  règle (au-delà du solde, période interdite) ». The number of days, the counting and the
  carry-over are not set: the decisions below follow the labour code and stay parameters where
  the ARPTC may differ.
- **`missions.md`**: no agent self-service portal; principle 9 (least privilege); every change
  audited, nothing deleted.
- **Already in place**:
  - `referentiels.TypeAbsence.compte_conge` (5.1): the days of absences of this type come off
    the annual leave balance; only « Congé annuel » (`CA`) has it;
  - `agents.Absence` (5.2): the absence, its circuit, early return (`date_fin_reelle`) and
    cancellation; its length in calendar days;
  - `agents.durees.anciennete_au()`: the seniority on a day, without the suspensions that do not
    count;
  - general parameters (`referentiels.Parametre`, `Cle`, `DEFINITIONS`), dated;
  - the validation workflow: `RegleApprobation` decides the Direction RH approval per operation
    type at submission; `verifications` checks an operation before it moves on.

## Scope

### In scope

- Public holidays in Référentiels, seeded with the DRC's legal holidays.
- The leave year, the days earned, the seniority bonus, the days taken, the carry-over and its
  expiry, the balance on a day.
- An opening balance per agent, for go-live.
- Leave beyond the balance sent to the Direction RH for approval.
- The « Congé annuel » card on the agent's fiche, the balance in the absence dialog, and a
  « Planning des congés » page by service and month.

### Out of scope

- « Période interdite » (blackout periods): not defined by the ARPTC yet.
- Paying untaken leave at exit (`CAR-17`, Milestone 6) and the leave allowance, if any.
- Importing balances (`REP-04`, data import phase); the opening balance is entered by hand.
- Maternity and sick leave (5.4); days of absence for pay (5.5).

## Decisions

### Public holidays **(asked)**

- **D1 — `referentiels.JourFerie`.** A name, a day and a month, and an optional year: without a
  year the holiday comes back every year, with one it falls on that date only (a moveable or
  one-off holiday). Dated like the other reference data (`date_ouverture`, `date_fermeture`), so
  a holiday created or abolished by law keeps the past right. Edited by the reference editors on
  a new « Jours fériés » tab, read by every Référentiels reader.
- **D2 — Seeded with the DRC's legal holidays.** A data migration opens, from 01/01/2015, the
  recurring holidays: 1 January (Nouvel an), 4 January (Martyrs de l'indépendance), 16 January
  (Laurent-Désiré Kabila), 17 January (Patrice-Émery Lumumba), 6 April (Simon Kimbangu), 1 May
  (Fête du travail), 17 May (Révolution et Libération), 30 June (Indépendance), 1 August (Fête
  des parents), 2 August (Génocide congolais) and 25 December (Noël). The ARPTC checks the list;
  the editors correct it.

### Counting **(asked)**

- **D3 — Working days, Monday to Friday.** A leave counts the days from its first day to its
  actual last day that are neither a Saturday, a Sunday nor a holiday open on that day. Only
  absences whose type counts against leave (`compte_conge`) count, and only while they are
  validated or awaiting validation; a rejected or cancelled leave counts nothing, a shortened
  one counts to its actual end. The absence keeps its calendar length (5.2 D2) and its type's
  maximum; the card and the dialog add the working days.
- **D4 — The leave year is the calendar year.** Each day of leave belongs to the year it falls
  in: a leave from 28 December to 8 January takes days from both years.

### Entitlement **(asked)**

- **D5 — One working day per month of service.** In a year, an agent earns
  `jours_conge_mois` days (a new general parameter, 1 by default, bounds 1 to 3) per whole month
  of service. The months of service are the seniority gained in the year
  (`anciennete_au(31/12) − anciennete_au(01/01)`, or to the day asked): a contract starting or
  ending in the year, an exit, and a suspension that does not count for seniority reduce them,
  as they reduce seniority.
- **D6 — One day more per five years of seniority.** The year's entitlement adds one day for
  every `anciennete_conge` years (a new general parameter, 5 by default, bounds 1 to 10) of
  seniority reached on 31 December of the year. The bonus is earned with the months, in
  proportion (rounded down to whole days).
- **D7 — Earned to date, and the year's entitlement.** On a day, SyRH shows both: the days
  earned so far (the whole months up to that day, with their share of the bonus) and the
  entitlement of the whole year if the agent stays in service. The balance uses the days earned
  to date.

### Carry-over and balance **(asked)**

- **D8 — Carried one year.** On 31 December, the days not taken move to the next year, where
  they are taken first. Whatever is left of them on 31 December of that next year is lost, and
  the card shows the days lost. A negative balance (leave approved beyond it) carries over as
  negative and is taken from the next year's days.
- **D9 — The balance on a day** = days carried in and not lost + days earned to date in the year
  − working days of leave in the year, validated or awaiting validation. The card shows each
  term.
- **D10 — Opening balance.** For go-live, Administration du personnel and its chef record an
  agent's « Solde initial »: a year and a number of days (may be negative, half days allowed),
  with a reason. It replaces the days carried into that year; SyRH computes nothing before it.
  One per agent; it goes through the validation circuit like any entry, is audited and never
  deleted (a correction is a new draft, or a correction while draft or rejected). Without one,
  SyRH computes from the agent's first contract.

### Beyond the balance **(asked)**

- **D11 — Direction RH approval beyond the balance.** At submission, a leave whose working days
  exceed the balance on its first day (counting the agent's other leave validated or awaiting
  validation) needs the Direction RH's approval, whatever the rule on the « Circuits de
  validation » tab says; within the balance it stops at the superior (5.2). The Validations
  page shows « Au-delà du solde : N jours ». The decision is taken at submission and kept, so a
  later change elsewhere does not move a leave already submitted.
- **D12 — Said before submitting.** The absence dialog and the card warn « Au-delà du solde :
  approbation de la Direction RH requise » before the leave is saved or submitted. Nothing is
  refused for the balance.

### Who

- **D13 — Same people as absences.** Administration du personnel and its chef record opening
  balances (new permissions `add_soldeconge`, `change_soldeconge`); every agent reader sees the
  balances and the planning. Reference editors edit the holidays.

### Screens **(asked)**

- **D14 — The « Congé annuel » card on the fiche.** For a year (the current one by default, a
  year picker): days carried in and their expiry, earned to date and for the year (with the
  seniority bonus), taken, awaiting validation, lost, and the balance; the year's leave with
  their working days; « Solde initial » for those who record it. Shown for agents with a
  contract.
- **D15 — The balance in the absence dialog.** For a type that counts against leave, under the
  dates: « N jours ouvrés · solde après : M jours », and the warning of D12.
- **D16 — The « Planning des congés » page.** By service (the unit tree, sub-units included)
  and month: one row per agent in service, one column per day, weekends and holidays shaded,
  leave validated filled and awaiting validation hatched, with a legend; previous and next
  month; a row opens the agent's fiche at the card. Annual leave only. Read by every agent
  reader; a menu entry under « Absences ».

## Findings

- **Where the history starts.** Without a validated opening balance, SyRH counts from the later
  of the year of the agent's first contract and the year the leave parameter opens (2015 in the
  seed). Before that year the card shows nothing. Leave from earlier years is therefore not
  counted: an agent hired before go-live needs an opening balance for a true figure.
- **Months follow seniority, so a suspension shifts them by days.** Months of service are read
  from seniority (which leaves suspensions out). Across a suspension the count of whole months in
  a year could dip by one from one day to the next; it is held at zero or above, never negative.
- **6 April and 2 August are seeded as holidays from 2023.** The seed opens them on 1 January
  2023, when the law that made them holidays took effect. The ARPTC must check that date and the
  list as a whole before go-live; they are edited on the « Jours fériés » tab.
- **The two leave parameters are seeded, unlike the others.** The other parameters start empty
  for the reference editors to fill in. These two start at 1 day a month and 5 years from 2015,
  the labour code's values, so balances work from the first day. They stay editable.
- **The reason for the Direction RH is kept on the operation.** The Validations page does not
  show each entry's content, so a leave beyond the balance carries « Au-delà du solde : N
  jours. » on its operation, set at submission (D11) and shown in the list and the dialog.
- **The card warns on a negative balance, not on each draft.** Drafts do not count against the
  balance (D9), so the card lists only leave submitted or validated, and warns when the balance is
  already below zero. The warning before a particular leave is submitted (D12) is in the absence
  dialog, under its dates.
