# Pay period — requirements

Roadmap phase **6.3 Pay period**: one month of pay, opened, worked on, submitted to the
validation circuit and closed. A closed month never changes (`REM-02` in part, `REM-10`). The
phases 6.4 to 6.14 attach what they compute to it.

Branch: `feature/pay-period`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-02`: open a monthly pay period and bring the validated variable items into it. This phase
    opens it; 6.9 brings the items.
  - `REM-10`: submit the pay to a validation circuit, then close it; a closed pay can no longer be
    changed, and any correction goes through the next month.
  - `REM-14`: closing is blocked while a variance is neither corrected nor justified (6.12).
- **`docs/questions-ouvertes.md`**, section 6: Rémunération prepares the monthly pay, its chef de
  service validates it, the Direction RH approves the closing, once for the whole pay. `Q20`
  (answered 2026-11-26): whether a kind of operation needs the Direction RH is a setting.
- **`missions.md`**, principles 5 (who enters does not validate), 7 (traceable) and 8 (nothing
  deleted).
- **Already in place**: the validation circuit (`validations.Operation`, 2.11), already used for
  operations about a month with no agent (`ReleveAbsences` 5.5, `ReleveJournaliers` 5.9): one row
  per submission, the rejected one kept and marked `remplace`; the « Paie » page with its
  « Rubriques » and « Barèmes » tabs (6.1, 6.2).

## Scope

### In scope **(asked)**

1. **The pay period**: one per month, open, in progress or closed.
2. **Closing through the circuit**: submitted by Rémunération, validated by its chef, approved by
   the Direction RH.
3. **The lock**: a submitted or closed month refuses changes, through one check that later phases
   call.
4. **The API, the admin and the roles.**
5. **The « Paie › Périodes » tab.**
6. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Bringing the month's variable items in | Phase 6.9 |
| Computing the pay, simulation | Phases 6.4 to 6.10 |
| Blocking the closing on uncomputed pay or unexplained variances | Phases 6.10 and 6.12, as checks added to D7 |
| Reopening a closed month | Not built **(asked)**: corrections go through the next month (`REM-10`) |
| Corrections from a closed month | Phase 6.14 |
| The dashboard's « Clôture de la paie » card | Not built **(asked)**: it keeps its sample figures until a later phase |
| Payment date, bank files | Phase 6.13 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### The period and its states

- **D1 — One period per month.** `paie.PeriodePaie`: the first day of its month, unique, never
  deleted, audited under `paie`.
- **D2 — Three states.**

  | State | Meaning |
  | --- | --- |
  | **Ouverte** | The month exists; pay work has not started |
  | **En cours** | Rémunération works on the pay, or it is in the circuit (D5) |
  | **Clôturée** | The closing is approved; nothing changes any more |

  Only the start of the work is stored; « Clôturée » is read from the closing's operation, as the
  monthly statements do, so the two cannot disagree.
- **D3 — Months follow each other.** The first period may be any month, so pay can start in SyRH
  when ARPTC decides. Each next one is the month after the last. Only one period at a time is
  « Ouverte ».
- **D4 — One month in progress.** « Démarrer le traitement » moves a month from « Ouverte » to
  « En cours », once the month before it is closed. The next month can therefore be opened while
  the current one is in the circuit, but not worked on.

### Closing

- **D5 — Through the circuit (asked).** « Soumettre la clôture » creates an operation of a new
  kind, « Clôture de la paie », about a month and no agent. The author's superior validates it,
  then the Direction RH approves, which closes the month. The kind's approval rule is created on.
  It stays a setting in « Référentiels › Circuits de validation » (`Q20`): switched off, the
  chef's validation closes the month.
- **D6 — Rejection.** A rejection needs a reason, as everywhere in the circuit. The month is then
  open to changes again, still « En cours », and is submitted again from its page. Each
  submission is a `CloturePaie` row with its own operation; a rejected one is kept and marked
  `remplace` when the next is made.
- **D7 — What blocks a submission.** The month must be « En cours » and not already submitted.
  The checks run again at validation and at approval. Phases 6.10 and 6.12 add theirs here.
  Until then, closing proves only that the circuit agreed: SyRH computes no pay yet.
- **D8 — Closed for good (asked).** A closed period cannot be changed or reopened by anyone, the
  Direction RH and the administrators included.

### The lock for later phases

- **D9 — One check.** `periodes.verifier_modifiable(periode)` refuses, in French, when the month
  is not « En cours », is in the circuit or is closed. It locks the period's row, so nothing is
  written between the check and a submission. Everything phases 6.4 to 6.14 store for a month
  goes through it.

### Pages and access

- **D10 — « Paie › Périodes »**, the first tab of « Paie ». The months, newest first, each with its
  state, where its closing waits (« À valider », « À approuver », « Rejetée ») and when it was
  closed. Opening a month shows the circuit's decisions, with who, when and the rejection reason.
  Buttons: « Ouvrir un mois », « Démarrer le traitement », « Soumettre la clôture », the last one
  with a confirmation that names the month.
- **D11 — In « Validations ».** The closing shows its month like the statements, with a link to
  « Paie › Périodes » for those who open Paie. It is submitted from the « Périodes » tab only.
- **D12 — Who.** Rémunération and its chef open, start and submit
  (`paie.view/add/change_periodepaie`, `paie.soumettre_cloture`). Whoever opens Paie reads; the
  others get `403`. The circuit decides who validates: the author never validates their own
  submission, so one submitted by the chef goes up to the directeur, who validates and approves
  at once, as the circuit already does.
- **D13 — No amounts in the circuit.** « Validations » is read by everyone with the Agents module:
  the operation shows the month and nothing about the pay.

## Findings

- **The state is never stored.** A month is closed when the operation of its current closing is
  validated, so the circuit needed no new hook and the two cannot disagree.
- **One author for the start.** Starting is the only change a period takes, so the period's last
  author is the one who started it; there is no separate column.
- **Two submissions at the same time** were tested on two database connections: the period's lock
  lets one through, and the other is told that the closing is being validated.
- **The demo accounts of Rémunération** had no agent, so the circuit refused them.
  `demo.remuneration` is now Kabeya Olivier, accountant in the Bureau Paie; a new demo agent,
  Matondo Célestin (`ARPTC/0017/2016`), heads the service for `demo.chef-remuneration`. Run
  `create_demo_agents` again to link them.
- **The walkthrough** showed a rejected closing as « Incomplet » under « Pièces » in « Mes
  saisies », though it has none to add. The column now shows a dash, for the monthly statements
  too.
- **« Paie » now opens on « Périodes »**, no longer on « Rubriques ».
