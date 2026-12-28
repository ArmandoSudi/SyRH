# Invoice entry and import — requirements

Roadmap phase **7.6 Invoice entry and import**: Social records the invoice a provider sends each month, line by line, by
hand or from an Excel file, exactly as it was received.

Branch: `feature/invoice-entry`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-11` (voucher number, patient, date, act, quantity, unit price, amount).
- **`Q13`**: hospitals send their invoices in Excel, and the ARPTC will define the columns later. As for the price lists
  (7.2), SyRH gives its own template until then.
- **What comes next**: the control against the vouchers and the price list (7.7), then what is disputed and what is paid,
  with its validation (7.8).
- **Already in place**: `apps/core/classeurs.py`, the providers, their price lists and the vouchers.

Decisions marked **(recommended)** were chosen for the product owner, who asked on 2026-12-28 for the recommended option
wherever a question is left.

## Scope

In scope: the invoice and its lines; entry by hand; import of an Excel file; correction and cancellation of an invoice
being entered; demo data, user guide and wrap-up.

| Out of scope | Where it goes |
| --- | --- |
| Anomalies, matching with the vouchers, the status « Facturé » | 7.7 |
| Accepted amounts, dispute statement, validation of the invoice | 7.8 |
| The payment itself | Outside SyRH: it does not keep the books |
| The provider's own file layout, a scan of the paper invoice | `Q70` |

## Decisions

- **D1 — An invoice** (`FactureSoins`) has a provider, the number the provider gave it, the month it covers, its date, one
  currency and the total it announces.
- **D2 — The same number is refused twice for one provider**, whatever the case and the spaces, unless the first was
  cancelled.
- **D3 — A line** (`LigneFacture`) has the voucher number, the patient, the day of the care, the act's code and label,
  the quantity, the unit price and the amount.
- **D4 — What the provider wrote is kept as it is (recommended).** A missing voucher number, an act without a code, an
  amount that is not quantity × price, a day outside the month: all are recorded, since 7.7 must report them. Only what
  cannot be read is refused: no day, no patient, no act at all, a number that is not one.
- **D5 — The total announced is typed, never computed.** The card shows it beside the sum of the lines.
- **D6 — The import takes SyRH's template**, one row per line, whole or refused with every error by row and column. It
  replaces the lines already there, after a warning, so that a corrected file can be sent again.
- **D7 — While « En saisie »**, the invoice and its lines are corrected freely. A line is withdrawn and an invoice
  cancelled, with a reason; neither is deleted. A cancelled invoice no longer changes.
- **D8 — The provider of an invoice does not change once it has lines**: they are read against that provider's vouchers and
  price list.
- **D9 — An import is one entry of the audit log**, the invoice's, with the file and the number of lines, as for a price
  list. Lines typed by hand have their own.
- **D10 — Rights**: Social and its chef write, the Direction RH reads, everyone else gets a 403. An invoice holds the
  names of patients: principle 9 applies.
- **D11 — « Social › Factures »** lists the invoices, newest month first, filtered by provider, month and state. An
  invoice opens on its card and its lines, by page, found by voucher, patient or act.
- **D12 — `create_demo_factures`** adds an invoice of the demo hospital, with lines that 7.7 will find right and wrong.
  Run again, it changes nothing.

## Open points

A new question, `Q70`. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| Which columns do the hospitals' invoices have? | SyRH's template (D6) |
| Can one invoice mix USD and CDF? | No: one currency per invoice (D1) |
| Must the paper invoice be scanned into SyRH? | No |

## Findings

- **F1 — The dialogs that read an Excel file share their parts**: `ChoixFichier.vue`, `ErreursFichier.vue` and
  `useFichier.ts`, taken out of the price-list dialog. The two viewsets share `Services` (`tarifs_views.py`).
- **F2 — The dialog of a line says what quantity × price gives** when the amount differs, and keeps the amount typed (D4).
