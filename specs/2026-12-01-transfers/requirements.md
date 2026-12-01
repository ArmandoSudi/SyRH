# Transfers and function changes — requirements

Roadmap phase **3.2 Transfers and function changes**: record a transfer (mutation) or a change of
function on the basis of its decision (`CAR-08`, first part). Second phase of Milestone 3 (Gestion
de carrière), on the pattern of [3.1 Promotions](../2026-12-01-promotions/requirements.md).

Branch: `feature/transfers`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-08`: record transfers and function changes, a function change requiring the same piece
    as a transfer. The rest of `CAR-08` (détachement, mise en disponibilité, return to service)
    is phase 3.4.
  - `SOC-02`, `SOC-03`: dated history, effective date distinct from entry date.
- **`docs/questions-ouvertes.md`**:
  - `Q39` (partial answer, 2026-11-26): a function change requires a transfer piece. Transfer and
    function change are one event kind.
  - `Q20`: approval by the Direction RH is configurable per type; the initial rule is off for
    Mutation (`validations/0002_regles_initiales`).
  - `Q22`: the signed decision is attached as a piece.
- **`missions.md`**: principles 3 (history never overwritten), 4 (no proof, no validation), 5 (who
  enters does not validate), 7 (traceable), 8 (never deleted); the validation rule (the author's
  superior validates, by function).
- **Already in place**:
  - `agents.Affectation` (phase 2.4): an agent's unit and function from a `date_effet`,
    start-only history, unique per agent and date, under contract, never deleted;
  - its kind is computed: a later assignment is a **Mutation** (`evenements_de()`); the event kind
    and operation type exist; the demo pieces require a Décision for it;
  - the validation circuit reads the assignments in force (`Affectation.objects.en_vigueur`) to
    find who holds a post and who validates whom (2.11), computed when read;
  - phase 3.1: the decision on `Classement`, the `circuit` flag, the change rules, the
    classification endpoint and the Carrière card with its dialog.
- **Next phases**: 3.3 interim assignments (a holder replaced for a period), 3.4 suspensions.

## Scope

### In scope

1. **Decision on the assignment**: reference and date on `agents.Affectation`, always required for
   a transfer or function change.
2. **Change rules** as in 3.1: dates, appended after the latest assignment, one change in progress.
3. **One holder per post of responsibility**: a unit has one chef de bureau, chef de service or
   directeur at a time.
4. **Entry by Gestion de carrière** from the Carrière card, under the 2.11 workflow, with correction
   while draft or rejected.
5. **Display**: the assignment history in the Carrière card (old → new unit and function, kind,
   decision, status); the decision on the timeline.
6. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Interim assignments (a post held for a period, replaced holder) | Phase 3.3 |
| Détachement, mise en disponibilité, return to service | Phase 3.4 |
| Effects on pay (transport, housing by site) | Milestone 6 reads validated assignments |
| Pinning submitted entries to the validators of their submission day | Not built (D11) |
| Withdrawing a draft | Not built, as in 3.1 |
| Correcting a validated assignment | Django admin |
| Decision columns in the data import template | Not built |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-01. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and phase 3.1.

### The record

- **D1 — The decision lives on `Affectation`.** **(asked)** `reference_decision` (text, up to 100
  characters) and `date_decision` (date), both or neither (check constraint), as on `Classement`.
  The previous unit and function are not stored: they are the previous assignment's.
- **D2 — One kind, Mutation.** **(asked)** A change of unit, of function, or of both is one event
  kind and one operation type, Mutation (`Q39`). For display only, the history says which changed:
  "Mutation" (unit), "Changement de fonction" (function), "Mutation et changement de fonction"
  (both). A new assignment with the same unit and function as the previous one is refused.
- **D3 — Decision always required.** **(asked)** A transfer or function change entered through the
  workflow requires `reference_decision` and `date_decision`. Rows without an operation (hiring
  before the workflow, import, demo) are not required to have one.
- **D4 — Dates.** **(asked)** As in 3.1: the effective date may be in the past (retroactive) or the
  future; the decision date cannot be in the future; the effective date stays under contract and
  unique per agent.
- **D5 — Appended at the end.** **(asked)** A change is dated after the agent's latest assignment,
  validated or pending, not rejected.
- **D6 — One change in progress.** **(asked)** While an agent has an assignment whose Mutation
  operation is a draft, submitted or awaiting approval, a new one is refused, naming it; a rejected
  one does not block.
- **D7 — The `circuit` flag.** As in 3.1, the change rules (D2 to D6) apply to a new row entered by
  the API or the admin (`circuit`), and once saved to a row whose operation is a Mutation.

### One holder per post

- **D8 — A post of responsibility has one holder.** **(asked)** A function whose hierarchy level is
  chef de bureau or higher (`Fonction.niveau_hierarchique` ≥ 2) is held by one agent at a time in a
  unit. An assignment to such a function in a unit is refused on `fonction` when, on its effective
  date, another agent's assignment in force there (validated or pending, not rejected) holds a
  function of the same level, naming the holder and the date. A holder whose own later assignment
  moves them out frees the post from that assignment's date: record the outgoing holder's transfer
  first.
- **D9 — Where D8 applies.** Every assignment entered through the workflow: transfers and function
  changes (D7) and the hiring form (2.9), which sets `circuit` on its assignment. Scripts, imports
  and the demo are not checked. Functions without a hierarchy level (juriste, comptable...) and
  attachés de bureau (level 1) are never limited.

### Event and workflow

- **D10 — Operation and approval.** Creating a change opens its Mutation operation in `brouillon`.
  **(asked)** The approval rule stays off: the superior's validation is enough; the Direction RH
  can switch it on. The Décision is the required piece (already in `create_demo_pieces`).
- **D11 — The circuit follows the validated posts.** **(asked)** Who validates is computed when
  read: once a transfer is validated and effective, entries submitted to the previous holder move
  to the new one. Nothing is migrated; a test covers it.
- **D12 — In force means validated.** Nothing changes in `affectation_au()` and `en_vigueur()`: the
  new post counts from its effective date once validated.

### Access and display

- **D13 — Who enters.** Gestion de carrière, through `agents.add_affectation` and
  `agents.change_affectation`; every profile that reads the agent record reads the history. The
  author never validates; correction while draft or rejected, frozen once submitted.
- **D14 — In the Carrière card.** **(asked)** The card shows two lists, "Postes" and "Classements",
  each newest first; "Nouvelle affectation" opens a dialog with the unit tree and the functions
  open on the effective date, the current post for reference, and the decision fields.
- **D15 — Timeline.** The timeline shows the decision of a Mutation in its details.

## Findings

- **Attaching the operation re-saved the row through every rule.** `ouvrir_operation` saves the
  row a second time to set its operation; rows from scripts and tests were then checked as
  transfers and refused for want of a decision. That save now skips the change rules: it changes
  nothing the row records.
- **A first assignment is not a transfer.** The admin's first assignment of an agent is marked
  `circuit` but has nothing to change from, so it needs no decision (D3 reads the previous row).
- **The hiring needs no `circuit` flag.** Its assignment already carries the Engagement
  operation when it is checked, which is what D9 keys on.
- **Same date, clearer message.** A change dated on the latest row's date is left to the unique
  constraint ("already an assignment on this date") rather than "after the latest row".
- **General refusals were hidden next to field errors.** `ApiError` moves `non_field_errors` into
  its message, so a dialog showing field errors dropped the general one (found in the
  walkthrough: the "same post" refusal). The career dialogs now read them with
  `messagesHorsChamps()`. The dependant dialogs (wife, child, end of status) have the same code
  and the same gap.
- **The scratch walkthrough needs `create_demo_sorties`.** The screenshot script's earlier
  sections read the exit and suspension reasons, which `create_demo_agents` does not load; its
  audit section also expects history the fresh scratch database does not have, so a partial run
  stops there after the requested shots are saved.

## Open points

- **Several holders by design?** If a unit legitimately has two chefs (a deputy, a co-head), D8
  needs an exception per function; none is known today.
- **Outgoing holder not yet moved**: D8 asks HR to record the outgoing holder's transfer first. If
  both decisions arrive together, the two entries are made in that order on the same day.
