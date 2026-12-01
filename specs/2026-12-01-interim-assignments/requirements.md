# Interim assignments — requirements

Roadmap phase **3.3 Interim assignments**: record that an agent holds a post of responsibility
by interim (intérim) for a period, on the basis of its decision, with the holder replaced
(`CAR-09`). Third phase of Milestone 3 (Gestion de carrière), on the pattern of
[3.1 Promotions](../2026-12-01-promotions/requirements.md) and
[3.2 Transfers](../2026-12-01-transfers/requirements.md).

Branch: `feature/interim-assignments`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-09`: record interims: post held, holder replaced, start and end dates, decision; pass
    the interim bonus to pay for the exact period. The pay part is Milestone 6.
  - Section 6 (flows to pay): Intérim, entered by Gestion de carrière, gives the interim bonus
    over the period.
  - `TRA-04`: alert before the end of an interim (phase 4.2).
  - `SOC-02`, `SOC-03`: dated history, effective date distinct from entry date.
- **`docs/questions-ouvertes.md`**:
  - `Q10`, `Q11` (answered 2026-11-26): the interim bonus is a pay item, its amount depends on
    the grade. Read by Milestone 6, not stored here.
  - `Q20`: approval by the Direction RH is configurable per type of operation.
  - `Q30` (answered 2026-11-26): the functions are attaché de bureau, chef de bureau, chef de
    service, directeur.
  - `Q31` (open): the pieces per event; the demo already requires a Décision for Intérim.
- **`missions.md`**: principles 3 (history never overwritten), 4 (no proof, no validation), 5 (who
  enters does not validate), 7 (traceable), 8 (never deleted); the validation rule (the author's
  superior validates, by function).
- **Already in place**:
  - `referentiels.Evenement.INTERIM` and its required pieces (`create_demo_pieces` asks a
    Décision); no `TypeOperation` yet;
  - `agents.Affectation` with its decision and the one-holder rule for posts of chef de bureau and
    higher (`Affectation.titulaire()`, 3.2 D8);
  - `ChangementCarriere`: the decision check and the change rules shared by 3.1 and 3.2;
  - the validation circuit (`apps/validations/circuit.py`), computed when read from the
    assignments in force;
  - the Carrière card with "Postes" and "Classements", the `carriere_views.py` endpoints, the
    career dialogs and `messagesHorsChamps()`.
- **Next phases**: 3.4 suspensions; 4.2 end-of-interim alert; Milestone 6 interim bonus.

## Scope

### In scope

1. **The interim record**: interim holder, post (unit and function), replaced holder, start and
   end dates, decision.
2. **Rules**: posts of responsibility only, dates under contract, no overlap per post or per
   agent, decision required.
3. **The circuit hands over**: during a validated interim, the interim holder validates in place
   of the replaced holder.
4. **Entry by Gestion de carrière** from the Carrière card, under the 2.11 workflow (a new
   Intérim operation type), with correction while draft or rejected.
5. **Display**: an "Intérims" list in the Carrière card, for the interim holder and for the
   replaced holder; the current interim on the summary; the event on the timeline.
6. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Interim bonus computed for the exact period | Milestone 6 (6.9 reads validated interims) |
| Alert before the end of an interim | Phase 4.2 |
| Ending an interim early or extending it | Not built; a validated interim is changed in Django admin **(asked)** |
| Interims of attachés de bureau or of functions without a level | Not built **(asked)** |
| A global list of current interims across agents | Not built; the Carrière card only **(asked)** |
| Interim columns in the data import template | Not built **(asked)** |
| Withdrawing a draft | Not built, as in 3.1 and 3.2 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-01. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and phases 3.1 and 3.2.

### The record

- **D1 — A model of its own, `agents.Interim`.** **(asked)** In the `agents` app, next to
  `Affectation` and `Classement`: `agent` (the interim holder), `unite`, `fonction`,
  `titulaire_remplace` (an agent, optional), `date_debut`, `date_fin`, `reference_decision`,
  `date_decision`, `operation`. An interim is not an `Affectation`: the agent keeps their own post,
  and the one-holder rule of 3.2 (D8) is untouched.
- **D2 — Posts of responsibility only.** **(asked)** The function's hierarchy level is chef de
  bureau or higher (`Fonction.niveau_hierarchique` ≥ 2); the unit and the function are open on
  the start date. Other functions are refused on `fonction`.
- **D3 — The replaced holder is computed.** **(asked)** On save, `titulaire_remplace` is the
  post's holder on the start date, read as in 3.2 (`Affectation.titulaire()` logic: validated or
  pending, not rejected, under contract). If the post is vacant, it stays empty: an interim of a
  vacant post is allowed. It is stored, since the decision names who is replaced, and recomputed
  when a draft or rejected interim is corrected. It is never set by hand through the API.
- **D4 — Not one's own post.** An agent cannot hold by interim the post they hold themselves on the
  start date (the computed holder is the agent): refused on `agent`.
- **D5 — Dates.** **(asked)** Start and end both required, end on or after start. The end date is
  the last day printed on the decision (inclusive, `daterange(date_debut, date_fin, '[]')`), as
  for contracts, so the pay phase reads the exact period. The period may be in the past
  (retroactive) or the future; the whole period lies within one of the agent's contracts; the
  decision date cannot be in the future.
- **D6 — No overlap.** **(asked)** One interim per post at a time (unit and function) and one
  interim per agent at a time, both as PostgreSQL exclusion constraints, with French messages
  naming the other interim in `clean()`. The constraints cover every row, rejected ones included:
  a rejected interim is corrected and resubmitted, not entered again.
- **D7 — Decision always required.** `reference_decision` and `date_decision`, both required for
  an interim entered through the workflow (`circuit`); both or neither as a database check, as on
  `Classement` and `Affectation`. Rows from scripts and the demo are not required to have one.
  Reuse the `ChangementCarriere` decision check; the "appended at the end" and "one change in
  progress" rules do not apply (interims are dated periods, kept apart by D6).

### Event and workflow

- **D8 — A new operation type, Intérim.** `TypeOperation.INTERIM = "interim"` (the value of
  `Evenement.INTERIM`). Creating an interim opens its operation in `brouillon`. The approval rule
  is added off by a data migration, as for Mutation: the superior's validation is enough; the
  Direction RH can switch it on. The Décision is the required piece (already in
  `create_demo_pieces`).
- **D9 — The event.** `Interim` joins `MODELES_EVENEMENT` and `evenements_de()`: kind Intérim,
  dated on its start; `DETAILS_EVENEMENT` gives the post, the replaced holder, the period and the
  decision to the timeline.
- **D10 — In force means validated.** An interim counts (circuit, summary, later pay) only once
  its operation is validated (or it has none), and only between its start and end dates
  inclusive. One reader, `Interim.objects.en_vigueur(jour)`, used by every consumer.

### The circuit hands over

- **D11 — The interim holder validates in place of the replaced holder.** **(asked)** In
  `circuit._titulaires(unite, jour)`, an interim in force on the day (D10) in that unit counts as
  holding its function's level there, and the replaced holder no longer counts as holding it that
  day. This covers `validateurs()` and `approbateurs()` (an interim directeur approves). An
  interim of a vacant post fills it. Nothing is stored: pending entries move to the interim
  holder on the start date and back to the replaced holder the day after the end date.
- **D12 — The author never validates.** The existing exclusion of the author's own agent applies:
  when the interim holder is the author, the level is skipped, as for a vacant level, and the
  entry goes up to the next superior. The interim holder's own entries still go through their own
  post's superiors (`circuit.poste()` is unchanged).

### Access and display

- **D13 — Who enters.** Gestion de carrière, through `agents.add_interim` and
  `agents.change_interim` (added to the group in `roles.py`); every profile that reads the agent
  record reads the interims. The author never validates; correction while draft or rejected,
  frozen once submitted.
- **D14 — In the Carrière card.** **(asked)** A third list, "Intérims", newest first: post, period,
  replaced holder (or "poste vacant"), decision, status, and a "en cours" tag when in force today.
  The replaced holder's card lists the same interim as "Remplacé par …". "Nouvel intérim" opens a
  dialog with the unit tree, the functions of level ≥ 2 open on the start date, the dates and the
  decision; the replaced holder is shown read-only once unit, function and start are chosen.
- **D15 — Summary and timeline.** The summary's current position adds "Intérim de <fonction>,
  <unité> jusqu'au <date>" while one is in force today; the timeline shows the Intérim with its
  details (D9).

## Findings

- **The dialog needs the holder before saving.** D14 shows the replaced holder once the post and
  the first day are chosen; nothing on the frontend can compute it, so the interims endpoint has
  a read-only `titulaire/` preview, which also explains a refusal (not a post of responsibility,
  the agent's own post). The model checks everything again on save.
- **The admin inline needs `fk_name`.** `Interim` has two foreign keys to `Agent` (the holder and
  the replaced holder); the inline on the agent page is keyed on `agent`. It moved from group 1
  to group 2 because a new row there opens its operation, which needs the event wiring.
- **Older tests counted things.** The agent page's inlines, the approval rules (now 9) and the
  agent detail's keys and queries (one more, fixed, for `interim_actuel`) are asserted by
  earlier phases' tests, updated here.
- **Replaced holder at level, not by name, in the circuit.** D11 drops whoever holds the
  interim's level in the unit by assignment, not only the stored replaced holder: one holder per
  level (3.2 D8) makes them the same, and a holder appointed mid-interim does not take the post
  back before the interim ends (see open points).
- **The demo interims are dated from today**, so the one in force stays in force whenever the demo
  is loaded; they are matched by agent and post to stay idempotent. Neither post is in the
  Direction RH circuit, so the demo validators do not change.
- **Walkthrough on the scratch servers (2026-12-01).** Every step passed: the in-force interim
  and summary line, the replaced-holder preview and refusals, the draft, validation by the chef de
  bureau, then the hand-over: her "À valider" box emptied and the interim holder
  (`demo.personnel`) saw and validated the waiting mutation; the replaced holder's card shows
  "Remplacé par …"; dark theme and phone width without horizontal scroll. The Décision was
  attached and the interim submitted from a Django shell, the browser tool having no file picker.
  The screenshot script's audit section stops on a fresh scratch database, as recorded in 3.2,
  after the requested shots are saved. The overlap refusal was checked by the automated tests
  only.

## Open points

- **A rejected interim blocks its period (D6)** until it is corrected, since withdrawing a draft is
  not built. If HR needs to abandon one, Django admin can change its dates; a withdraw action may
  be needed later.
- **Holder transferred during the interim**: the stored replaced holder (D3) is the one named on
  the decision; if a new holder is appointed mid-interim, the interim keeps validating until its
  end date. HR records the early end in Django admin if the decision says so.
- **Two functions of the same level in one unit** would be two posts for D6 (keyed on the function).
  None is known today.
