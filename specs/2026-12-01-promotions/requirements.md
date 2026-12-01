# Promotions — requirements

Roadmap phase **3.1 Promotions**: record a promotion or an échelon advancement on the basis of its
decision: old and new grade, effective date, decision reference (`CAR-06`). First phase of
Milestone 3 (Gestion de carrière).

Branch: `feature/promotions`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-06`: record a promotion or an advancement on the basis of the promotion document: old and
    new grade, effective date, decision reference.
  - `CAR-07`: pass the new base salary to payroll from the effective date, with a back-pay
    (rappel) when the decision is retroactive. Payroll is Milestone 6; this phase only makes the
    new grade readable in force from its effective date.
  - Section 7.2 (events feeding pay): Promotion, avancement → new base salary, possible rappel.
  - `REM-13`: a pay variance is linked to the event causing it, promotion included (Milestone 6).
- **`docs/questions-ouvertes.md`**:
  - `Q20`: approval by the Direction RH is configurable per type of operation; the initial rules
    already turn it on for Promotion and off for Avancement d'échelon (migration
    `validations/0002_regles_initiales`).
  - `Q22`: nothing circulates outside the Direction RH; the signed decision is attached as a piece.
  - `Q39`: whether an échelon advancement always needs a decision is still open; the pending
    assumption is "decision optional".
- **`missions.md`**:
  - lifecycle step 2, professional evolution;
  - principles 2 (one source of truth), 3 (history never overwritten, effective date distinct
    from entry date), 4 (no proof, no validation), 5 (who enters does not validate),
    7 (traceable), 8 (never deleted).
- **Already in place**:
  - `agents.Classement` (phase 2.4): an agent's échelon from a `date_effet`, start-only history,
    unique per agent and date, under contract, never deleted; its grade and catégorie are read
    through the échelon;
  - the event kind of a classification is computed, never stored (`evenements_de()`): a later row
    is a **Promotion** when its grade differs from the previous row's, an **Avancement
    d'échelon** otherwise; both kinds already exist in `Evenement` and `TypeOperation`;
  - required pieces per event kind (phase 2.7): demo data requires a Décision for Promotion and
    makes it optional for Avancement;
  - the validation workflow (phase 2.11) and the "in force means validated" rule:
    `classement_au()` already ignores rows whose operation is not validated;
  - the agent summary with its timeline (phase 2.10) and the Dépendants card pattern (2.12 to
    2.14);
  - today a classification can only be added after hiring through Django admin; there is no HR
    screen for it.
- **Next phases**: 3.2 transfers and function changes (same pattern on `Affectation`), 3.5
  seniority, 6.2 pay scales by grade, 6.14 retroactive adjustments.

## Scope

### In scope

1. **Decision on the classification**: a decision reference and a decision date on
   `agents.Classement`, required for a promotion.
2. **Upward-only rule**: a new classification is higher than the one it follows.
3. **Entry by Gestion de carrière** of a promotion or an échelon advancement, from one form, under
   the 2.11 workflow, with correction while draft or rejected.
4. **Display**: a Carrière card on the agent summary with the classification history (old and new
   grade, effective date, decision, workflow status); the decision on the timeline and the Pièces
   page.
5. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| New base salary and back-pay (rappel) | Phase 6.2 (pay scales) and 6.14 (retroactive adjustments) read validated classifications |
| Transfers and function changes | Phase 3.2 |
| Downgrades (rétrogradation) | Phase 3.8, as the effect of a sanction |
| Lists of agents eligible for advancement (`CAR-13`) | "Later" in the roadmap |
| Automatic échelon advancement by seniority | Not planned; Q39 open |
| Withdrawing a draft classification change | Not built (see "Open points") |
| Correcting a validated classification | Django admin, as for the other records, until a correction phase |
| Decision columns in the data import template | Not built: imported rows keep empty decision fields |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-01. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and earlier phases.

### The record

- **D1 — The decision lives on `Classement`.** **(asked)** Two fields are added to
  `agents.Classement`: `reference_decision` (text, up to 100 characters, blank allowed) and
  `date_decision` (date, null allowed). No separate promotion table: the classification history
  stays the one source of truth for grades (principle 2). The **old grade** is not stored: it is
  the agent's previous classification, read when displayed.
- **D2 — One form, two kinds.** **(asked)** The same entry records a promotion (grade change) and
  an échelon advancement (same grade, higher échelon). The kind stays computed from the previous
  row, as today (`evenements_de()`); the user does not choose it.
- **D3 — Upward only.** **(asked)** A classification that follows another must be higher: a higher
  catégorie (`Categorie.rang`), or the same catégorie and a higher grade (`Grade.rang`), or the
  same grade and a higher échelon (`Echelon.numero`). A promotion may land on any échelon of the
  higher grade. An equal or lower classification is refused on `echelon` with a French message.
  The previous row is the agent's latest classification before the effective date, whether
  validated or pending (pending rows take part in the history rules, 2.11). Downgrades belong to
  sanctions (3.8). The hiring classification and imported rows have no predecessor and are not
  checked.
- **D4 — Decision required for a promotion, optional for an advancement.** **(asked)** A
  classification entered through the workflow whose kind is Promotion requires both
  `reference_decision` and `date_decision`; for an Avancement d'échelon both are optional (`Q39`
  assumption). When one is given, the other is required too. Rows without an operation (hiring,
  import, entered before the workflow) are not required to have a decision.
- **D5 — Dates.** **(asked)** The effective date may be in the past (a retroactive decision; the
  back-pay is computed in 6.14) or in the future (a decision taking effect later). The decision
  date cannot be in the future. The effective date stays under contract (2.4 D10) and unique per
  agent (2.4).
- **D6 — Appended at the end of the history.** A new classification change is dated after the
  agent's latest classification, validated or pending. Inserting a row in the middle of the
  history would change the computed kind of the row after it and break D3 for that row.
- **D7 — One change in progress at a time.** While an agent has a classification whose operation
  is a draft, submitted or awaiting approval, a new classification change is refused with a French
  message naming it. A rejected one does not block: it can be corrected and resubmitted. This
  keeps D3 and D6 readable for the validator.

### Event and workflow

- **D8 — Operation type follows the kind.** Creating a classification change opens its operation
  in `brouillon`, of type `promotion` or `avancement` according to the computed kind. Correcting
  a draft or rejected row recomputes the kind and updates the operation's type, which is allowed
  only while the operation is modifiable.
- **D9 — Approval rule.** **(asked)** Promotion goes to the Direction RH for approval, Avancement
  d'échelon stops at the superior's validation. These are already the initial rules
  (`0002_regles_initiales`); no migration changes them, and the Direction RH can still switch them
  per type.
- **D10 — Pieces.** The Décision is the required piece of a Promotion and optional for an
  Avancement (already in `create_demo_pieces`); the 2.7 pieces check refuses submitting a
  promotion without it.
- **D11 — In force means validated.** Nothing changes in `classement_au()`: a classification counts
  from its effective date once its operation is validated. Before that the agent keeps their
  previous grade everywhere (summary, list, search filters).

### Access

- **D12 — Who enters.** Gestion de carrière enters and corrects classification changes, through
  the existing `agents.add_classement` and `agents.change_classement` permissions. Every profile
  that reads the agent record reads the classification history and its decision. The author never
  validates (2.11).
- **D13 — Corrections.** **(asked)** The author corrects a classification change while its
  operation is a draft or rejected, as for dependants; a submitted one is frozen
  (`check_operation_libre`). A validated one is corrected in Django admin only. No withdraw.

### Display

- **D14 — Carrière card.** **(asked)** The agent summary gets a Carrière card: the classification
  history newest first (old → new classification, kind, effective date, decision reference and
  date, workflow status), and a "Nouveau classement" button opening a dialog, shown to holders of
  `agents.add_classement`. The dialog filters échelons to those open on the effective date and
  shows the current classification for reference.
- **D15 — Timeline and pieces.** The timeline shows the decision reference and date of a Promotion
  or Avancement in its details (`DETAILS_EVENEMENT`); the Pièces page lists them as today.

## Findings

- **A grade replaced at a date is the same grade.** The demo grid replaces AT2 in 2025 by a new
  grade row with the same code. Comparing grade ids called the move to the new grid a promotion,
  in the timeline as well as in the new rules. The kind now compares grade codes (unique at any
  date, classification D3), in the model, the history, the timeline and the dialog (D2).
- **The upward rule needs to know an entry is a change.** The operation is opened after the row
  is saved, so `check_rules` cannot read its type on creation. The API and the admin mark a new
  row with `circuit`; once saved, the operation's type says it.
- **The demo needed the chef de bureau account.** The pending promotion is entered and validated
  only when `demo.carriere` and `demo.chef-bureau-carriere` exist and are linked to their agents;
  run `create_demo_users` before `create_demo_agents`.

## Open points

- **Q39** (does an échelon advancement always need a decision?) is still open: if the answer is
  yes, D4 becomes "required for both" and the Avancement piece becomes mandatory, a reference data
  change plus one rule.
- **Withdrawing a draft**: an abandoned draft blocks new changes for the agent (D7) until it is
  submitted and rejected. If that is a nuisance in practice, a later phase adds a withdraw action
  to the workflow for every operation type.
- **Downgrades** wait for sanctions (3.8), which will need an exception to D3.
