# Suspensions — requirements

Roadmap phase **3.4 Suspensions**: record a mise en disponibilité (2 years, one renewal) or a
détachement on the basis of its decision, its renewal, and the agent's return to service; while
suspended, the agent and their dependants receive nothing (`CAR-08`, `Q4`). Fourth phase of
Milestone 3 (Gestion de carrière), on the pattern of
[3.3 Interim assignments](../2026-12-01-interim-assignments/requirements.md).

Branch: `feature/suspensions`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `CAR-08` (second part): record détachements and mises en disponibilité with their decision
    and dates, suspend pay, bonuses, allowances and care vouchers over the period, dependants
    included, alert before the end and record the return to service.
  - Section 2.3: mise en disponibilité for 2 years, renewable once; détachement.
  - `SOC-02`, `SOC-03`: dated history, effective date distinct from entry date.
- **`docs/questions-ouvertes.md`**:
  - `Q3` (answered 2026-11-26): seniority is suspended during a mise en disponibilité; it does not
    count toward the 30 years. Counting is phase 3.5.
  - `Q4` (answered 2026-11-26): a suspended agent receives no ARPTC benefit, financial or service
    (medical cover included), for themselves or their dependants.
  - `Q32` (open): the real positions, their maximum length and renewals; HR maintains them as
    `referentiels.TypeSuspension` rows.
  - `Q20`: approval by the Direction RH is configurable per type of operation.
- **`missions.md`**: principles 3 (history never overwritten), 4 (no proof, no validation), 5 (who
  enters does not validate), 6 (rules are parameters), 7 (traceable), 8 (never deleted); the
  fixed rules on détachement and mise en disponibilité.
- **Already in place**:
  - `referentiels.TypeSuspension` (phase 1.6): code, name, required document type, "counts toward
    seniority", maximum length in months and maximum renewals (empty: no limit); demo rows DISPO
    (24 months, 1 renewal) and DETA (no limit);
  - `referentiels.Evenement` has Détachement, Mise en disponibilité and Reprise de service;
    `create_demo_pieces` requires a Décision for all three;
  - `StatutAgent` foresees Détaché and En disponibilité, taking precedence over En activité;
  - the validation circuit (2.11, 3.3 interims), the one-holder rule (`titulaire_du_poste()`,
    3.2), the Carrière card and the career dialogs.
- **Next phases**: 3.5 seniority (reads the suspensions and `compte_anciennete`); 4.2 end of
  suspension alert; Milestones 6 and 7 give nothing to a suspended agent.

## Scope

### In scope

1. **The suspension record**: type, period, decision; a renewal is a new period linked to the
   previous one.
2. **The return to service**: a Reprise event, with its date and document, that ends the
   suspension.
3. **Rules**: periods within the type's maximum and renewals, under contract, no overlap.
4. **Effects of a validated suspension**: the agent's status, off the validation circuit, post
   freed, and one reader for the later pay and social modules.
5. **Entry by Gestion de carrière** from the Carrière card, under the 2.11 workflow, with
   correction while draft or rejected.
6. **Display**: a "Positions" list in the Carrière card, the status on the summary and in the agent
   list, the events on the timeline.
7. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Seniority suspended during a mise en disponibilité | Phase 3.5 reads the suspensions |
| Alert before the end of a suspension, or a reprise overdue | Phase 4.2 |
| Pay, allowances and care vouchers withheld | Milestones 6 and 7, through the D14 reader |
| A global list of suspended agents and awaited reprises | Not built; the Carrière card and the agent list filter **(asked)** |
| Suspension columns in the data import template | Not built **(asked)** |
| Correcting a validated suspension or reprise | Django admin |
| Withdrawing a draft | Not built, as in 3.1 to 3.3 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-01. The others follow
from the cahier des charges, `missions.md`, `tech-stack.md` and phases 3.1 to 3.3.

### The record

- **D1 — Two event models.** **(asked)** `agents.Suspension`: `agent`, `type_suspension`,
  `date_debut`, `date_fin`, `reference_decision`, `date_decision`, `renouvelle` (the period it
  renews, optional), `operation`. `agents.Reprise`: `agent`, `suspension` (the period it ends,
  one reprise per period), `date_reprise`, `reference_decision`, `date_decision`, `operation`.
  Both in the `agents` app, never deleted.
- **D2 — Its kind comes from the type.** `TypeSuspension` gains `evenement`: Mise en disponibilité
  or Détachement (a data migration sets it on the existing rows, DISPO and DETA). It gives the
  suspension's event kind, operation type and the status label. A type cannot change kind once
  used.
- **D3 — End date required.** **(asked)** Every period has its planned last day, from the decision,
  inclusive (`daterange(date_debut, date_fin, '[]')`, as for contracts and interims). When the type
  has a maximum length, the last day is at most `date_debut` + that many months − 1 day.
- **D4 — Dates.** The type is open on the first day; the first day falls within one of the agent's
  contracts; the period may be in the past or the future; the decision date cannot be in the
  future. One agent's periods never overlap (exclusion constraint, rejected rows included, as for
  interims).
- **D5 — Decision always required** for a suspension or a reprise entered through the workflow
  (both or neither as a database check), reusing `AvecDecision`.

### Renewal

- **D6 — A renewal is a new linked period.** **(asked)** It names the period it renews
  (`renouvelle`), has the same type, starts the day after that period's last day and carries its
  own decision. The renewed period must be validated and have no reprise.
- **D7 — The renewal limit.** The number of renewals in a chain (the periods linked through
  `renouvelle`) is at most the type's `renouvellements_max`; empty means no limit. One more is
  refused on `renouvelle`, naming the limit. A period is renewed once at most (unique
  `renouvelle`).

### Return to service

- **D8 — An explicit reprise ends the suspension.** **(asked)** The agent is suspended from the
  first day of a chain until the day before its validated reprise. The reprise names the latest
  period of the chain; its date is after that period's first day and may be before its last day
  (early return) or after it (late return).
- **D9 — Past the end without a reprise.** **(asked)** The agent stays suspended after the planned
  last day; the Carrière card and the summary flag "Reprise attendue depuis le <date>". A renewal
  is still possible while no reprise is recorded.
- **D10 — After a reprise**, the chain is closed: no renewal; a new suspension is a new chain.

### Event and workflow

- **D11 — Operations.** `TypeOperation` gains `disponibilite`, `detachement` and `reprise` (the
  values of `Evenement`). Creating a suspension or a renewal opens an operation of its type's kind;
  a reprise opens a Reprise de service operation. Approval rules are added off, as for Mutation
  and Intérim; the Direction RH can switch them on. The required piece is the type's
  `type_document` for a suspension (as `FinDependance.piece_exigee` does) and the Reprise's
  `PieceRequise` rows for a reprise.
- **D12 — Events.** Both models join `MODELES_EVENEMENT` and `evenements_de()`: a suspension dated
  on its first day (kind from its type, "Renouvellement" in its details when it renews), a reprise
  on its date; `DETAILS_EVENEMENT` gives the type, period, decision and the period renewed or
  ended.
- **D13 — In force means validated.** Only validated suspensions and reprises count, through one
  reader, `Agent.suspension_au(jour)`: the validated chain in progress on the day (started on or
  before it, without a validated reprise on or before it), or None.

### Effects **(asked)**

- **D14 — Status everywhere.** `StatutAgent` gains `DETACHE` ("Détaché") and `EN_DISPONIBILITE`
  ("En disponibilité"), from the chain's kind, taking precedence over En activité in `statut_au()`
  and `with_statut()`; the agent list filters on them; the summary header shows them.
- **D15 — Off the validation circuit.** A suspended agent neither validates nor approves: their
  assignment does not count in `circuit._titulaires()` on the day, so entries go to the next
  superior up. Their own `circuit.poste()` is None while suspended, so they cannot submit entries.
- **D16 — Post freed.** `titulaire_du_poste()` ignores a holder whose validated suspension covers
  the day: the one-holder rule (3.2 D8) lets another agent be appointed, and an interim (3.3) of
  that post shows it as vacant.
- **D17 — One reader for later modules.** `Agent.beneficie_au(jour)` is False while the agent is
  suspended (D13); Milestones 6 and 7 read it for the agent and, through the agent, for their
  dependants (`Q4`). The dependant readers (`conjoint_a_charge`, `enfants_a_charge`) are unchanged:
  the dependants keep their status, only the benefits stop.

### Access and display

- **D18 — Who enters.** Gestion de carrière, through `agents.add_suspension`,
  `agents.change_suspension`, `agents.add_reprise` and `agents.change_reprise`; every profile that
  reads the agent record reads them. The author never validates; correction while draft or
  rejected, frozen once submitted.
- **D19 — In the Carrière card.** **(asked)** A "Positions" list, newest first: kind, period
  (renewals grouped under their chain), decision, status, "En cours", "Reprise attendue", and the
  reprise when recorded. Buttons: "Nouvelle suspension" (refused while one is in progress),
  "Renouveler" on the latest period of a chain in progress, "Reprise de service". Each opens a
  dialog with the server's messages under their fields.

## Findings

- **The kind needed a field.** Nothing on `TypeSuspension` said which types are a mise en
  disponibilité and which a détachement, so D2 added `evenement`; the migration sets it from the
  code or name of the existing rows, and the reference-data screen and every fixture got the new
  required field.
- **A pending suspension blocks a new one.** The "no new chain before the reprise" rule reads
  validated and pending periods, like the other career histories: a draft keeps the agent's next
  suspension waiting, a rejected one does not.
- **A suspended interim holder keeps the level held.** When the holder of an interim in force is
  suspended, the replaced holder does not take the post back for the circuit: the level stays
  held and the entries go up to the next superior (a test covers it).
- **An agent can be asked to validate an entry about themselves.** Entered by `demo.carriere`,
  the chef de bureau's own suspension went to the chef de bureau, since the circuit follows the
  author, not the agent concerned. The walkthrough had `demo.chef-carriere` enter it instead,
  validated by `demo.direction`. No rule was added (see open points).
- **Fixed extra queries.** The status and `reprise_attendue` read the suspension in progress;
  `suspension_au()` is cached per agent instance so the agent detail stays at a fixed number of
  queries (8). Older tests that list the statuses, the detail's keys, the approval rules (now 12)
  and the agent page's inlines were updated.
- **Demo suspensions skip without types.** `create_demo_agents` leaves them out unless
  `create_demo_sorties` has loaded the suspension types.
- **Walkthrough on the scratch servers (2026-12-02).** Every step passed: Ngalula's chain and the
  refused second renewal; Kahindo "Détaché" with "Reprise attendue depuis le 01/11/2026"; the
  chef de bureau's mise en disponibilité entered by `demo.chef-carriere` and validated by
  `demo.direction` in Validations; her status "En disponibilité" and the list filter finding her;
  `demo.carriere`'s two waiting entries moved to `demo.chef-carriere`; her reprise entered in the
  dialog (a same-day date refused under its field), then validated: still suspended today, back
  "En activité" and in the circuit from the reprise date, tomorrow (checked from the shell, since
  the reprise follows the first day). Dark theme, light theme and phone width without horizontal
  scroll. The Décisions were attached and the suspension and reprise submitted from a Django
  shell (no file picker in the browser tool); the reprise was validated through
  `services.valider`, the service behind the Validations page.

## Open points

- **Approval by the Direction RH.** A suspension stops all pay; the approval rules start off, as
  for transfers. The Direction RH may want them on.
- **Interim of a suspended holder's post (D16).** The interim shows "poste vacant" rather than
  naming the suspended holder. If HR wants the suspended holder named as replaced, D3 of 3.3 needs
  an exception.
- **Suspension beyond the contract's end.** D4 checks the first day only; a fixed-term contract
  ending during a suspension is left to HR.
- **Real positions and their limits** remain `Q32`: HR enters them in the reference data.
- **Validating an entry about oneself.** The circuit does not skip the agent an entry concerns;
  a chef de bureau may be asked to validate their own suspension when an attaché enters it. A
  rule may be wanted ("the agent concerned never validates").
