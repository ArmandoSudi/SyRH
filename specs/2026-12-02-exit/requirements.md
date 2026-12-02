# Exit — requirements

Roadmap phase **3.6 Exit**: record an agent's exit with its reason, its date and its supporting
document; once validated, the agent is out of service everywhere and the record is kept, never
deleted (`CAR-16`, `CAR-18`, `CAR-19`, `Q2`). Sixth phase of Milestone 3 (Gestion de carrière),
on the pattern of [3.4 Suspensions](../2026-12-01-suspensions/requirements.md).

Branch: `feature/exit`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-16`: record the exit: reason, effective date, supporting document (decision of
    retirement, licenciement, révocation or inaptitude, resignation letter, death certificate).
  - `CAR-18`: on a death, identify the ayants droit from the recorded dependants.
  - `CAR-19`: deactivate the exited agent in every module (pay, care vouchers, attendance)
    without deleting the record.
  - `CAR-17`, `REM-08` (final settlement) and `CAR-20` (exit documents) come later.
- **`docs/questions-ouvertes.md`**:
  - `Q2` (partial answer, 2026-11-26): the exit reasons are licenciement, révocation, inaptitude,
    death and retirement; whether resignation stays is still open.
  - `Q20`: approval by the Direction RH is configurable per type of operation.
- **`missions.md`**: principles 4 (no proof, no validation), 5 (who enters does not validate),
  6 (rules are parameters), 7 (traceable), 8 (nothing is physically deleted: agents who leave are
  deactivated and archived).
- **Already in place**:
  - `referentiels.MotifSortie` (1.6): code, name, required document type, flags `retraite` (counts
    in the retirement forecasts) and `deces` (the exit goes to the heirs); demo reasons RET-ANC,
    RET-AGE, DEM, DCD; `Evenement.SORTIE` and its pieces;
  - the agent is never deleted (database trigger, 2.1); `StatutAgent` foresees « Sorti »;
  - 3.4: `Agent.suspension_au`, `with_suspension()` / `suspendus()`, the circuit and
    `titulaire_du_poste()` leaving suspended agents out, `beneficie_au()`;
  - 3.5: seniority in `durees.py`;
  - 2.14: `conjoint_a_charge(jour)` and `enfants_a_charge(jour)`, the dependants on a day.
- **Next phases**: 3.7 retirement forecast; Milestone 6 final settlement (6.16); 9.1 exit
  documents.

## Scope

### In scope

1. **The exit record**: reason, last day in service, decision; one per agent; the reason's piece.
2. **Its effects once validated**: status « Sorti », no new entries after it, off the circuit and
   post freed, no benefits, seniority stops, sign-in refused.
3. **Ayants droit on a death**: the dependants on the date of death.
4. **Entry by Gestion de carrière** from the Carrière card, under the workflow with the Direction
   RH's approval.
5. **Display**: the Sortie block in the Carrière card, the header, the timeline, the agent list.
6. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Final settlement (prorata, leave not taken, indemnities) | Milestone 6 (6.16) |
| Exit documents (attestation, certificat de fin de service) | Phase 9.1 |
| Retirement forecast (30 years, 65 years) | Phase 3.7 |
| Cancelling or correcting a validated exit | Django admin |
| Rehiring an exited agent | Not built: entries after the exit are refused (D7) |
| A list of the exits of a period | Not built **(asked)** |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-02.

### The record

- **D1 — A Sortie event.** **(asked)** `agents.Sortie`: `agent` (one exit per agent), `motif`
  (`referentiels.MotifSortie`), `date_sortie`, `reference_decision`, `date_decision`, `operation`;
  never deleted.
- **D2 — The date is the last day in service.** **(asked)** `date_sortie` is included, like a
  contract's last day: the agent is out of service from the next day.
- **D3 — Dates.** The reason is open on that day; the agent is under a contract on that day; the
  date is on or after the agent's latest dated entry (contract start, assignment, classification,
  suspension or reprise, interim start); it may be in the past or the future (a planned
  retirement); the decision date cannot be in the future.
- **D4 — Decision always required** through the workflow (`AvecDecision`, both or neither as a
  database check).
- **D5 — The reason's piece.** The required piece is the reason's `type_document` (as for
  suspensions); the exit's event kind is Sortie.
- **D6 — Resignation stays data.** **(asked)** Exit reasons remain reference data: Démission stays
  in the demo list and HR closes it in Référentiels if `Q2` says so. No code depends on a reason's
  code; only the `retraite` and `deces` flags are read.

### Effects of a validated exit **(asked)**

- **D7 — No new entries after it.** A contract, assignment, classification, interim, suspension,
  reprise, wife, child or end of dependant status dated after the exit date is refused, naming the
  exit. A pending exit (draft, submitted) already blocks, a rejected one does not. Documents can
  still be uploaded and attached (the exit's own decision).
- **D8 — Status « Sorti ».** `StatutAgent.SORTI` from the day after the exit, ahead of every other
  status; the agent list's default filter (En activité) hides exited agents and the status filter
  finds them; the header shows « Sorti le <date> ».
- **D9 — Off the circuit, post freed.** From the day after, the agent neither validates, approves
  nor submits, and does not hold a post (`titulaire_du_poste()`), as for a suspension.
- **D10 — No benefits, seniority stops.** `beneficie_au()` is False from the day after; seniority
  and the 30-year career stop after the exit date.
- **D11 — Sign-in refused.** **(asked)** From the day after a validated exit, the user account
  linked to the agent can no longer sign in, nor use an open session, with a French message; the
  account is kept.

### Death

- **D12 — Ayants droit.** **(asked)** For a reason marked `deces`, the exit lists the wife and the
  children who were dependants on the date of death (`conjoint_a_charge`, `enfants_a_charge`);
  nothing is changed on them. Milestones 6 and 7 read them.

### Workflow, access and display

- **D13 — Operation and approval.** **(asked)** `TypeOperation.SORTIE`; the approval rule is added
  **on**: the superior validates, then the directeur approves, as for a hiring; the Direction RH
  can switch it off.
- **D14 — Who enters.** Gestion de carrière (`agents.add_sortie`, `agents.change_sortie`); every
  profile that reads the agent record reads the exit. The author never validates; correction while
  draft or rejected, frozen once submitted.
- **D15 — Screens.** **(asked)** The Carrière card gets a « Sortie » block: « Enregistrer la
  sortie » (reason, last day, decision), the exit with its status, and the ayants droit for a
  death. The timeline shows the Sortie with its reason and decision.

## Findings

To be filled during implementation.

## Open points

- **Resignation (`Q2`)**: kept as a reason in the demo until the stakeholders answer.
- **Exit during a suspension**: allowed (an agent may retire while en disponibilité); the suspension
  simply ends with the exit, without a reprise.
- **Posthumous child**: a child born after the agent's death is refused by D7; the stakeholders may
  want an exception for the ayants droit.
