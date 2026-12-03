# Sanctions and distinctions — requirements

Roadmap phase **3.8 Sanctions and distinctions**: record an agent's disciplinary sanctions and
distinctions on their decision, with their possible effect on pay (`CAR-11`). Eighth and last
phase of Milestone 3 (Gestion de carrière), on the pattern of
[3.4 Suspensions](../2026-12-01-suspensions/requirements.md) and
[3.6 Exit](../2026-12-02-exit/requirements.md).

Branch: `feature/sanctions-distinctions`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-11`: record disciplinary sanctions and distinctions, with their possible effect on pay;
  - the agent's record (section 4) lists sanctions and distinctions in the career path.
- **`docs/questions-ouvertes.md`**:
  - `Q20` (answered): approval by the Direction RH is configurable per type of operation; the
    hypothesis puts the sanction under approval;
  - `Q22` (open): SyRH records the signed decision (reference, date) with its piece;
  - `Q31` (open): the demo requires a decision (DEC) for both events.
- **`missions.md`**: principles 4 (no proof, no validation), 5 (who enters does not validate),
  6 (rules are parameters), 7 (traceable), 8 (nothing is physically deleted).
- **Already in place**:
  - `referentiels.Evenement.SANCTION` and `DISTINCTION` with their required pieces (1.5);
  - the 3.4 pattern: a dated reference table with its document type (`TypeSuspension`), the
    `AvecDecision` mixin, the event wiring (`MODELES_EVENEMENT`, `DETAILS_EVENEMENT`), the career
    viewset and dialog, the Carrière card;
  - `check_apres_sortie()` (3.6) for every event model;
  - a field-level read restriction already exists for contact details (`agents.view_coordonnees`).
- **Next phases**: 6.9 variable items intake reads the pay effects; a révocation stays an exit
  (3.6), not a sanction here.

## Scope

### In scope

1. **Two reference tables**: types of sanction and types of distinction, in Référentiels.
2. **The sanction and the distinction records** on a decision, with their pay effect.
3. **Entry by Gestion de carrière** from the Carrière card, under the workflow.
4. **Restricted reading of sanctions.**
5. **Display**: the Carrière card, the timeline.
6. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Applying the deduction or the bonus to a payslip | Milestone 6 (6.9) |
| Révocation and licenciement | Exit (3.6) |
| A disciplinary commission's workflow, hearings | Not built: the signed decision is recorded (Q22) |
| A sanction erased from the record after some years | Not built |
| A list of the entries of a period | Not built **(asked)**; reporting milestone |
| Cancelling a validated entry | Django admin |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-03.

### The reference tables

- **D1 — Two dated tables.** **(asked)** `referentiels.TypeSanction` and
  `referentiels.TypeDistinction`: code, name, required document type, opening and closing dates,
  never deleted, in a « Sanctions et distinctions » tab of Référentiels edited by Gestion de
  carrière and the administrator (like exit reasons and suspension types).
- **D2 — The pay rule of a type.** **(asked)** A sanction type says whether it carries a
  **deduction** (`retenue`: the record then gives a percentage and a number of months) and whether
  it has **dates** (a mise à pied: start and end); a distinction type whether it carries an
  **amount** (a one-off bonus).
- **D3 — Demo lists.** Sanctions: Avertissement, Blâme, Retenue sur traitement (deduction),
  Mise à pied (dates and deduction). Distinctions: Lettre de félicitations, Prime exceptionnelle
  (amount), Médaille du mérite. Each requires the decision (DEC).

### The records

- **D4 — A sanction.** `agents.Sanction`: agent, type, date of effect, reason (free text), for a
  deduction `taux_retenue` (1 to 100 %) and `mois_retenue` (1 to 12), for dated types `date_fin`
  (inclusive, on or after the date of effect, which is the first day), the decision, the
  operation; never deleted.
- **D5 — A distinction.** `agents.Distinction`: agent, type, date, reason, for a bonus `montant`
  (positive, in Congolese francs), the decision, the operation; never deleted.
- **D6 — Fields follow the type.** The deduction fields are required when the type carries one
  and refused otherwise; likewise the dates and the amount. A type's flags may not change once it
  is used (as the suspension's kind, 3.4).
- **D7 — Dates.** The type is open on the date of effect; the agent is under a contract on that
  date; not after a pending or validated exit (`check_apres_sortie`); the decision date cannot be
  in the future and is on or before the date of effect. Several entries may share a date.
- **D8 — Decision always required** through the workflow (`AvecDecision`).
- **D9 — The type's piece** is the required piece (`piece_exigee`, as for suspensions).
- **D10 — A mise à pied changes no status.** **(asked)** Its dates are shown; the agent stays in
  service (status, circuit, benefits unchanged); the pay effect is the deduction.
- **D11 — The pay effect is read later.** **(asked)** `Sanction.retenue_au(mois)` and
  `Distinction.montant` are stored and shown; Milestone 6 applies them. Only validated entries
  count.

### The workflow

- **D12 — Two operation types.** `TypeOperation.SANCTION` and `DISTINCTION`; the sanction's
  approval rule **on**, the distinction's **off**; both stay configurable. **(asked)**
- **D13 — Entry by Gestion de carrière.** **(asked)** Gestion de carrière and its chef create and
  correct (while draft or rejected); the superior validates; the Direction RH approves a
  sanction.

### Reading

- **D14 — Sanctions are restricted.** **(asked)** The model's view permission `agents.view_sanction`, held
  by the profiles opening Carrière (Gestion de carrière, its chef, Direction RH, Auditeur), reads
  the sanctions: in their list, in the timeline and in the event pieces. Other agent readers see
  the distinctions only; the sanctions are absent, not hidden behind a count.
- **D15 — Display.** **(asked)** A « Sanctions et distinctions » list in the Carrière card, most
  recent first, with an add button for each and a dialog showing the type's fields; the timeline
  shows both events with their details.

## Findings

- **One date for a mise à pied's start** (D4, 2026-12-03): the date of effect is the first day,
  so a mise à pied adds only its end date.
- **The view permission is Django's own** (D14): `agents.view_sanction`. The Auditeur gets it
  through a new `READ_PERMISSIONS` list in `roles.py`, so its demo account does not become
  Django-admin staff (`EXTRA_PERMISSIONS` gives that).
- **The decision documents stay in Pièces des agents** (D14): a reader without
  `agents.view_sanction` no longer sees the sanction in the timeline, but the decision document
  itself is listed on the agent's documents page unless its document type is confidential. Make
  DEC confidential, or give sanctions their own confidential document type, if that matters.
- **Amounts in francs** (D5): `toLocaleString('fr-FR')` groups digits with a narrow no-break
  space the app's font does not draw; `formatFrancs` uses a no-break space instead.
- **Demo agent** (group 5): the entries go to Bahati (`ARPTC/0005/2012`), who is not linked to a
  demo account, so no demo user sees their own sanctions.
