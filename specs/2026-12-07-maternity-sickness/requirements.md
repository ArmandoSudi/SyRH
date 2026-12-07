# Maternity and sickness — requirements

Roadmap phase **5.4 Maternity and sickness**: maternity leave of three months and sick leave from
one day to six months, with its cumul, both flagged for pay (`ADM-05`, `ADM-06`, `Q8`). Fourth
phase of Milestone 5 (Administration du personnel); it builds on the absence types (5.1), the
absences (5.2) and the Direction RH approval hook of annual leave (5.3).

Branch: `feature/maternity-sickness`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-05`: maternity leave of three months: dates, certificate; the period goes to pay, and
    the transport component is not paid during it;
  - `ADM-06`: sick leave from one day to six months and its cumul; the period goes to pay, with
    a deduction on salary (its scope still to confirm);
  - `REM-27`: pay applies both (Milestone 6).
- **Open question Q8**, partly answered on 26 November 2026: transport is withheld in full during
  maternity leave; sick leave brings a deduction. Still open: whether that deduction covers
  transport only or the whole salary, and whether it is pro rata.
- **Open questions, table of operations**: sick leave is entered by Administration du personnel
  with the certificat médical and validated by the Chef de service. The Direction RH does not
  approve it, but follows « absences longues ou répétées (alerte) ».
- **`missions.md`**: medical records hold only what is needed; principle 9 (least privilege);
  every change audited, nothing deleted.
- **Already in place**:
  - `referentiels.TypeAbsence`: `MAL` (« Retenue sur salaire », 6 months) and `MAT`
    (« Transport non versé », 3 months), both with a certificat médical; rules fixed once used;
  - `agents.Absence`: the circuit, early return (`date_fin_reelle`), cancellation; the maximum
    duration is checked absence by absence, so several certificates can pass six months unseen;
  - `validations.services.approbations`: hooks that send an operation to the Direction RH at
    submission, with the reason (5.3 D11);
  - the alert engine: calculators, alert types with lead times and recipient groups.

## Scope

### In scope

1. A « nature » on the absence types that marks maternity and sickness.
2. Maternity entry: female agents, three months set by SyRH, expected and actual birth dates.
3. The sick leave cumul over 12 months, and the Direction RH approval past the limit.
4. The dialog and the fiche for both.
5. A monthly list for pay.
6. Three alerts: sick leave limit near, return from maternity, repeated sick leave.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Computing the deductions | Milestone 6 (`REM-27`) |
| Other absences in the monthly list | Phase 5.5 |
| Sending a month to pay and freezing it | Milestone 6 |
| Adding the newborn as a dependant | Already in place: the child is recorded on its own |
| Paternity leave | « Congé de circonstance » (5.1) |
| Diagnosis or any medical detail | Never recorded (`missions.md`) |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-07.

### The absence types

- **D1 — `TypeAbsence.nature`.** `ordinaire` (default), `maladie` or `maternite`. The rules below
  read it, never the code, which editors may change. Fixed once absences use the type, like its
  other rules. « Maladie » and « Maternité » types need a maximum duration and may not count
  against annual leave.
- **D2 — Existing types.** A data migration marks the `MAL` and `MAT` types, used or not, when
  they meet D1; a type that does not is left « ordinaire » for the editors to correct.

### Maternity **(asked)**

- **D3 — Female agents only.** A maternity absence for a male agent is refused.
- **D4 — The last day is set by SyRH.** The user enters the first day. The last day is the first
  day plus the type's maximum duration (three months), minus one day, whatever last day the API
  receives. When the agent's contract ends sooner, the last day is the contract's. An early
  return stays possible once validated (5.2 D14).
- **D5 — Birth dates.** Two optional dates, `naissance_prevue` and `naissance`, on maternity
  absences only, each within three months of the first day, before or after. The actual date
  may not be in the future. It can be recorded or corrected once the leave is validated, outside
  the circuit and audited. Neither moves the leave.
- **D6 — Who reads the birth dates.** Administration du personnel, Social, their chefs and the
  Direction RH, the profiles that open the certificat médical in the demo (a new permission,
  `agents.view_naissance_absence`). The API leaves them out for everyone else. The certificate
  follows the confidentiality of its document type (5.2 D15).

### The sick leave cumul **(asked)**

- **D7 — Rolling 12 months.** The cumul on a day is the number of calendar days of sick leave in
  the 12 months ending that day, across all certificates and « maladie » types. Leave validated
  or awaiting validation counts; drafts, rejected and cancelled leave do not; a shortened leave
  counts to its actual end.
- **D8 — The limit.** The type's maximum duration counted in days from the leave's first day:
  six months are 181 to 184 days. A single leave of exactly six months therefore never passes it.
- **D9 — Past the limit, the Direction RH approves.** At submission, a sick leave whose cumul on
  its last day passes the limit needs the Direction RH, whatever the rule on « Circuits de
  validation », with the reason « Au-delà de six mois de maladie : N jours. » (the duration read
  from the type). The decision is kept, as for annual leave. A single absence longer than the
  type's maximum stays refused (5.2 D5).
- **D10 — Said before submitting.** The dialog shows the cumul after the leave and warns when
  the Direction RH will have to approve.

### For pay **(asked)**

- **D11 — A monthly list, « Maladie et maternité ».** For a month and a service (sub-units
  included), one row per validated leave with a day in the month: agent, type, the leave's
  dates, its first and last day in the month, its calendar days in the month, and the effect on
  pay. A leave over two months shows in both, each with its own days.
- **D12 — Live, not frozen.** The list reads the absences as they are: a leave shortened or
  cancelled later changes a past month. Freezing comes with pay (Milestone 6).
- **D13 — Who reads it.** Administration du personnel, Rémunération, their chefs and the
  Direction RH (a new permission, `agents.view_absences_paie`); `403` for the others.
  No amounts, birth dates or pieces on the list.

### Alerts **(asked)**

- **D14 — Sick leave limit near** (`LIMITE_MALADIE`, 30 days). For an agent on validated sick
  leave today, the due date is the first day the cumul would pass the limit if the leave went on
  without a break, even past its planned end. To Administration du personnel, its chef and the
  Direction RH.
- **D15 — Return from maternity** (`RETOUR_MATERNITE`, 15 days). The due date is the day after
  the actual last day of a validated maternity leave. To Administration du personnel and its
  chef.
- **D16 — Repeated sick leave** (`MALADIES_REPETEES`, 366 days). At least `maladies_repetees`
  separate validated sick leaves (a new general parameter, 3 by default, bounds 2 to 12) started
  in the last 12 months. Leaves with no working day between them count as one. The due date is
  the day the count falls back under the parameter, so the alert opens at once and closes by
  itself; a further leave opens a new one. To the Direction RH.
- **D17 — Same engine.** Lead times and recipients are edited with the other alert types. Agents
  who have left are skipped.

### Screens

- **D18 — The absence dialog.** For maternity: the first day, the last day computed and read
  only, the two birth dates. For sickness: « N jours · cumul sur 12 mois : M jours sur L » and
  the warning of D10. Maternity types are not offered for a male agent.
- **D19 — The fiche.** The « Absences » card shows the sick leave cumul today when it is above
  zero, the birth dates on a maternity leave for those who read them, and « Date de naissance »
  on a validated one for those who record absences.
- **D20 — The page.** « Maladie et maternité », a menu entry under « Planning des congés » for
  the profiles of D13: the month with previous and next, the service, the list; a row opens the
  agent's fiche at its absences.

## To confirm with the ARPTC

- **Three months or fourteen weeks.** The ARPTC's answer is three months (about 13 weeks). The
  Congolese labour code is understood to give 14 weeks; to check before go-live. The length is
  the type's maximum duration, so a change needs a successor type, not code.
- **The scope of the sick leave deduction** (`Q8`), needed for Milestone 6, not for this phase.
- **The rolling 12 months and the approval past six months** are the product owner's choice; the
  cahier des charges only asks for the cumul to be followed.

## Findings

- **A validated exit also ends a maternity leave (D4 extended).** The last day is the earliest of
  three months, the end of contracts that follow each other without a gap, and a validated exit.
- **The audit log hid nothing by field.** The Auditeur opens the audit log but may not read the
  birth dates (D6). The log's detail now leaves those two fields out for readers without
  `view_naissance_absence`.
- **The reason of an absence is read by every profile that opens Agents.** « Motif » is free text,
  so a diagnosis written there is visible to all, while the certificate is confidential. The user
  guide says not to write one; the ARPTC may want the reason of a sick leave restricted.
- **A « maladie » type set « Sans validation » skips the Direction RH.** Without an operation there
  is nothing to approve. « Maladie » is seeded with validation; the cumul still counts the leave.
- **A leave entered late does not reopen later ones.** Each leave is checked against the 12 months
  before its own last day, at its submission; leave already submitted keeps its decision (D9).
- **A new certificate opens a new « limit near » alert.** The alert is about the leave in progress,
  so a following certificate resolves it and opens its own (D14).
- **Two of the previews have their own address.** The sick leave preview is
  `/api/agents/<id>/maladies/apercu/`, and `/api/agents/<id>/maternite/apercu/` gives the dialog
  the last day, which depends on the contracts.
