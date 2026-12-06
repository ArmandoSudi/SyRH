# Absences — requirements

Roadmap phase **5.2 Absences**: recording an agent's absences by type, with the supporting
document the type requires and the validation circuit (`ADM-02`, `ADM-03`). Second phase of
Milestone 5 (Administration du personnel); it builds on the absence types of phase 5.1.

Branch: `feature/absences`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-01`: Administration du personnel enters the days of absence; no time-clock interface
    (`Q14`);
  - `ADM-02`: absences by type: congé annuel, congé de circonstance, maladie, maternité,
    mission, absence autorisée, absence injustifiée;
  - `ADM-03`: the supporting document each type requires (certificat médical, ordre de
    mission);
  - `ADM-04` (annual leave, phase 5.3), `ADM-05`/`ADM-06` (maternity and sick leave, phase 5.4),
    `ADM-07` (unpaid absences to pay after validation, phase 5.5 and Milestone 6), `ADM-08`
    (monthly attendance, phase 5.7) read what 5.2 records.
- **Open question Q8**, partial answer of 26 November 2026: during maternity leave the transport
  is withheld in full; sick leave, one day to six months, brings a deduction on salary during
  the leave (its scope still to confirm, `ADM-06`). Phase 5.1 seeded « Maladie » as « Transport
  non versé » from the earlier hypothesis.
- **`missions.md`**: no agent self-service portal in this version; principle 9 (least
  privilege); every change audited, nothing deleted.
- **Already in place**:
  - `referentiels.TypeAbsence` (phase 5.1): pay effect, optional piece, maximum duration in days
    or months, counts against leave, needs validation; its rules are fixed once used
    (`RegleFixeMixin`, relation still to be wired);
  - the validation workflow (`validations.Operation`, `TypeOperation`, the circuit of the
    author's superiors, rules per operation type on the « Circuits de validation » tab);
  - agent documents (`agents.Document`) with confidential document types, and links from
    documents to events (`PieceJointe`, `MODELES_EVENEMENT`), frozen once submitted;
  - the pattern of an agent event with a dated type that names its piece (`Sanction`,
    `DecisionAgent`), its section on the agent's fiche, and `Agent.objects.hors_service()`.

## Scope

### In scope

1. **`agents.Absence`**: an agent, a type, a first and a last day, a reason, its operation in
   the circuit, its pieces; cancelled or shortened, never deleted.
2. **The type's rules on entry**: piece needed to submit, maximum duration, no overlap, only
   while in service.
3. **The circuit**: draft, submit, validate or reject; a type without validation is validated at
   once.
4. **Cancel and shorten** a validated absence.
5. **API** under `/api/agents/`, an « Absences » section on the agent's fiche and an
   « Absences » page in the menu.
6. **The « Maladie » correction**: a data migration sets it to « Retenue sur salaire ».
7. **Demo absences, user guide, walkthrough, roadmap, changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Annual leave entitlement, balance, carry-over, planning | Phase 5.3 |
| Sick leave cumul, maternity specifics | Phase 5.4 |
| Days of absence per month for pay, transmission to pay | Phase 5.5, Milestone 6 |
| Monthly attendance report, absenteeism rate | Phase 5.7 |
| Working days and public holidays | Phase 5.3, when the rule is known **(asked)** |
| Agents requesting their own leave | Self-service portal, a later version |
| Absences signalled by Formation (`FOR-06`) | Formation module |

## Decisions

### The record

- **D1 — `agents.Absence`.** Agent, `type` (`referentiels.TypeAbsence`), `date_debut` and
  `date_fin` (both included), `motif` (free text, optional), `operation` (the circuit), pieces
  through `PieceJointe`. Audited; never deleted. `absence` joins `TypeOperation` and
  `MODELES_EVENEMENT`.
- **D2 — Calendar days.** **(asked)** The length is `date_fin − date_debut + 1`, every day
  counted. Working days and public holidays come with annual leave (5.3), once ARPTC gives the
  rule; 5.3 may then count leave days differently without changing the record.
- **D3 — The type is open on the first day.** A type closed by then is refused, as for the
  other dated types.

### The type's rules **(asked)**

- **D4 — Piece needed to submit.** When the type requires a piece, a draft may be saved without
  it, but submitting (or recording a type without validation) needs an attached document of that
  document type, open on the first day (`ADM-03`).
- **D5 — Maximum duration.** An absence longer than the type's `duree_max` is refused: in days,
  the length (D2); in months, a `date_fin` after the first day plus that many months, minus one
  day. Each absence is checked on its own; the sick leave cumul is phase 5.4.
- **D6 — No overlap.** Two absences of the same agent may not share a day, whatever their
  types. Rejected and cancelled absences do not count; a shortened one counts up to its new end.
- **D7 — Only while in service.** The agent is under contract, not exited and not suspended
  (disponibilité, détachement) on any day of the absence.
- **D8 — Rules fixed once used.** `TypeAbsence.RELATION` points to the absences, so the type's
  pay effect, piece, duration and flags stop changing once an absence uses it (phase 5.1 D7).

### Who and the circuit

- **D9 — Administration du personnel records.** **(asked)** Its agents and its Chef de service
  create, edit drafts, submit, cancel and shorten absences, for any agent. The circuit is the
  usual one: the author's superiors validate, never the author; the Direction RH approves only
  when the « Circuits de validation » rule of the type says so (none by default).
- **D10 — Readers.** Whoever reads agent files reads their absences (the fiche section and the
  page); the « Absences » page is in the menu for those profiles.
- **D11 — A type without validation is validated at once.** **(asked)** Recording it checks
  every rule, piece included, and stores it validated, with no operation.
- **D12 — Statuses.** Brouillon, soumise, à approuver, validée, rejetée come from the operation;
  `annulée` is the absence's own (D13). A rejected absence is corrected and resubmitted, as
  elsewhere.

### After validation **(asked)**

- **D13 — Cancel.** A validated absence is cancelled with a reason (`date_annulation`,
  `motif_annulation`, `annule_par`); it stays in the history and the audit, counts for nothing
  and frees its days. Not through the circuit: the cancelling is audited.
- **D14 — Shorten (early return).** A validated absence gets an actual last day,
  `date_fin_reelle`, from its first day to the day before its planned last day; the planned
  dates stay, and the change is audited. Later phases read the actual end.

### Pieces

- **D15 — Pièces des agents rules.** **(asked)** The piece is uploaded with the entry, or
  chosen among the agent's documents, and linked through `PieceJointe`. The document type's
  confidentiality decides who opens it; others see that a piece is attached, not its content.
  In the demo, a certificat médical opens for Social, its Chef de service and the Direction RH
  only.

### Screens

- **D16 — The agent's fiche.** **(asked)** An « Absences » section: the agent's absences, newest
  first, with type, dates, length, status and piece; « Ajouter une absence » for Administration
  du personnel, and on a row: submit, edit a draft, cancel, shorten.
- **D17 — The « Absences » page.** **(asked)** Every absence, filtered by agent, type, service,
  period and status, paginated; a row opens the agent's fiche at its absences. French labels.

### Maladie

- **D18 — « Maladie » becomes « Retenue sur salaire ».** **(asked)** A data migration changes
  the open `MAL` type to `retenue_salaire`, only while it is still « Transport non versé » and no
  absence uses it; otherwise it leaves it alone. The scope of the deduction stays open (`Q8`,
  `ADM-06`) and is applied in Milestone 6.

## Findings

- **The seeded types open on the migration day, so nothing can be recorded before it.** The
  absence types phase (its D8) opens the seven seeded types on the day the migration runs. An
  absence from before that day finds no open type: the demo command backdates the unused seeded
  types to 01/01/2015, like its other reference data. In production, the reference editors must
  correct the opening date before past absences are entered or imported, while the types are
  still unused (afterwards their rules are frozen).
- **Administration du personnel reads the certificat médical (D15 changed).** The walkthrough
  showed that Administration du personnel, who enters the absence, could neither upload nor open
  its certificat: in the demo, `CMD` opened for Social and the Direction RH only, and uploading a
  confidential type needs the same groups. The demo now adds Administration du personnel and its
  Chef de service to `CMD`. In production, the groups of each confidential piece an absence type
  requires must include the people who record absences. To be confirmed by the ARPTC.
- **A refused upload showed nowhere.** The add dialog sent the upload's field errors (on the
  type or the file) to fields it does not have. They now show under the piece, and nothing is
  recorded.
- **The piece of an absence « Sans validation » is not frozen.** Pieces are frozen when an
  operation is validated; an absence validated at once has no operation, so its piece can still
  be detached from the agent's documents page. Left as it is: the absence and the detachment are
  both in the audit log. To revisit if the ARPTC wants those absences locked too.
- **Date pickers stay open after typing a date.** In the dialogs, a typed date leaves the
  calendar open until a day is clicked or the dialog is clicked elsewhere, as in the other forms
  (PrimeVue's behaviour). No change.
- **The type filter takes the type's id and matches on its code.** The « Absences » page sends
  the chosen type's id; the list matches every type with the same code, so a type closed and
  reopened under the same code keeps all its absences in one filter.
