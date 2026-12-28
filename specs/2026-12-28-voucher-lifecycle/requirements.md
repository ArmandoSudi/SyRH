# Voucher lifecycle — requirements

Roadmap phase **7.5 Voucher lifecycle**: Social knows, for every care voucher, whether it can still be used, was used,
has run out or was cancelled.

Branch: `feature/voucher-lifecycle`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-04` (follow the status: issued, used, invoiced, expired, cancelled), `TRA-04` (alert on
  an expired voucher), `SOC-M-13` (a voucher cancelled or expired on the day of the care is an anomaly).
- **`missions.md`**: history is never overwritten (principle 3); who enters does not validate (principle 5); nothing is
  deleted (principle 8); a suspended or exited agent has no medical cover.
- **Left by the earlier phases**: a mistaken voucher stays in the list (7.3, D5); a check does not say whether the
  voucher was used (7.4, D18); what becomes of a voucher whose agent leaves before using it (`Q68`).
- **No hospital uses SyRH** (`NF-11`): that a voucher was used is learnt from the provider, or from its invoice.

The product owner asked on 2026-12-28 that every remaining phase be built in turn, with the recommended option wherever
a question is left. Decisions marked **(recommended)** were chosen that way.

## Scope

In scope: the status of a voucher; marking it used; cancelling it; the vouchers whose right has ended; the alert before
a voucher expires; demo data, user guide and wrap-up.

| Out of scope | Where it goes |
| --- | --- |
| « Facturé » | 7.7: only an invoice line matched to the voucher gives it (D3) |
| Refusing an invoice line for its voucher's status | 7.7 |
| Extending an expired voucher | A new voucher is issued |
| A provider marking a voucher by itself | `Q69` |

## Decisions

- **D1 — The status is computed, never stored**, on a given day, by one reading, `BonDeSoins.objects.avec_statut(jour)`:
  the first that holds of cancelled, used, expired, issued. An issued voucher expires the day after its last day with
  no task to run.
- **D2 — An emergency's voucher is « Utilisé »** as soon as it is validated: its care is already given. Before that it
  has no status; its step in the circuit shows instead.
- **D3 — « Facturé » is never set by hand (recommended).** It arrives with the invoice (7.7), as one more case of D1.
- **D4 — « Marquer utilisé »** records the day of the care: a row `UtilisationBon`, one in force per voucher. The day is
  between the issue and the last day of validity, and not in the future. It is offered on an expired voucher too, since
  the provider's word often comes late; it is refused on a cancelled one.
- **D5 — A wrong mark is withdrawn**, with who and when, and the voucher takes back its former status. The row stays.
- **D6 — « Annuler le bon »** asks for a reason and is final: a row `AnnulationBon`, one per voucher, never changed. A
  used voucher is not cancelled: its mark is withdrawn first, if it was wrong. An expired one may be.
- **D7 — A validated emergency is cancelled by the chef de service only (recommended)**: it undoes what a superior
  validated. An emergency waiting or rejected does not count, so there is nothing to cancel.
- **D8 — A cancelled voucher is no longer printed.** A used or expired one still is, as a duplicate for the files.
- **D9 — The check says it first**: a cancelled voucher, with the day and the reason; a used one, with the day of the
  care; an expired one. The code of a cancelled voucher is still recognised: the paper may be in circulation.
- **D10 — A right that ends after the issue does not cancel the voucher by itself (recommended).** SyRH lists the issued
  vouchers whose beneficiary, or provider, is no longer covered today, with the reason, and Social decides: the agent may
  already be at the hospital. The rules are those of 7.3, `refus()`, read again today.
- **D11 — « Bon de soins bientôt expiré »** is an alert type of the engine, on the last day of validity of the vouchers
  still « Émis », 3 days before by default, received by Social and its chef. Its label carries the number only: no
  provider and no care type leaves Social by email.
- **D12 — Rights**: Social and its chef mark, withdraw and cancel; the Direction RH reads. Everyone else gets a 403.
- **D13 — Audited** under the module Social, like the voucher.
- **D14 — Screens**: the list shows and filters by status; the card shows the use, the cancellation and the actions; a
  notice above the list counts the vouchers of D10 and opens them.
- **D15 — `create_demo_bons`** marks one voucher used and cancels one. Run again, it changes nothing.

## Open points

`Q68` is completed; the merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| Is a voucher honoured when the agent leaves or is suspended before using it? | Social decides voucher by voucher (D10) |
| Must a cancellation be validated? | No for an ordinary voucher, the chef's own act for an emergency (D7) |

## Findings

- **F1 — `Agent.suspension_au()` reads the suspensions already loaded** with the agent. The search of D10 needed it to
  stay at a fixed number of queries; the agent's page saves one query too.
- **F2 — The notice counts the open vouchers only**: an expired voucher whose right has ended needs no decision (D10).
- **F3 — `docs/user-guide.html` weighs 73 MB** with its images and is rebuilt once at the end of each milestone instead of
  at each phase, so that the repository does not grow by as much each time.
