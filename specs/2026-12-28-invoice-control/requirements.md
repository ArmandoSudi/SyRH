# Invoice control — requirements

Roadmap phase **7.7 Invoice control**: SyRH compares each line of a provider's invoice with the voucher it names and with
the provider's price list, and lists what does not agree, with the amount it contests.

Branch: `feature/invoice-control`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-12` (match each line with a voucher), `SOC-M-13` (compare the prices), `SOC-M-14` (the
  statement of differences, by line and in total), and its list of anomalies (section 8.3). `SOC-M-04`: the status
  « Facturé ». `SOC-M-10`: the price list is the one of the day of the care.
- **Already in place**: the invoices (7.6), the vouchers and their status (7.3 to 7.5), the price lists (7.2).
- **What comes next**: 7.8 lets Social decide on each line, prints the statement for the provider, and has the amount
  validated.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: the control, its screen and its Excel statement; the status « Facturé » of a voucher.

Out of scope: accepting a line all the same, the document sent to the provider, the amount to pay and its validation (7.8);
a care vouchers' use per agent (7.9).

## Decisions

- **D1 — The control is computed, never stored.** `controle.py` reads the invoice, the vouchers and the price lists as they
  stand. A voucher cancelled or a price corrected afterwards shows at once.
- **D2 — A line is matched by the number of the voucher (recommended)**, never guessed from the patient's name. `bs-26-12`
  is read as `BS/26/00012`.
- **D3 — The anomalies of a line**, all of them listed, not only the first:

  | Anomaly | When | Contested |
  | --- | --- | --- |
  | Sans bon | No number, no voucher with this number, or an emergency not validated | All |
  | Bon déjà facturé | The voucher is on an invoice recorded before, not cancelled; or the same voucher, act and day come twice in this one | All |
  | Bon annulé | The voucher is cancelled | All |
  | Hors validité | The day of the care is before or after the voucher's days | All |
  | Autre patient | The patient is not the voucher's beneficiary (D4) | All |
  | Autre prestataire | The voucher sends to another provider | All |
  | Acte hors grille | No price list that day, no code, or a code it does not have | All |
  | Autre devise | The price list has this act in the other currency | All |
  | Prix trop élevé | The unit price is above the price list | The excess |
  | Erreur de calcul | The amount is not quantity × unit price | The excess, if any |

- **D4 — A patient is recognised** whatever the case, the accents and the order of the names. A name with fewer words than
  the voucher's is accepted if it has at least two and all are the beneficiary's.
- **D5 — A price below the price list is not an anomaly**: the ARPTC pays what is invoiced.
- **D6 — The amount admitted** of a line is zero when an anomaly contests it all; otherwise the smaller of the amount
  written and quantity × the smaller of the two prices. The amount contested is the rest.
- **D7 — The invoice's own anomaly**: its total is not the sum of its lines. A total above the sum contests the excess too.
- **D8 — Several lines on one voucher are normal**: a stay in hospital has many. Only the same act on the same day twice is
  an anomaly, on the second line.
- **D9 — « Facturé »** is a new status of a voucher: a line of an invoice of its provider, not cancelled, carries its
  number. It comes after « Annulé » and before the others. A voucher « Facturé » can neither be marked used nor cancelled:
  the line must be corrected first.
- **D10 — « Contrôle », beside « Lignes »** on an invoice, gives the three totals (invoiced, admitted, contested), the
  number of lines by anomaly, and those lines, by page, with the reasons and the amount contested. One anomaly can be
  chosen. **« État des écarts »** gives them all in Excel.
- **D11 — Rights**: those of the invoices. Social and the Direction RH read the control; it writes nothing.
- **D12 — The two readings of the prices stay in `tarifs.py`**; the control reads many at once with a third,
  `LecteurDePrix`, held to the same answers by a test.

## Open points

`Q71`, a new question. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| Does a stay that goes on after the voucher's last day need another voucher? | Yes: reported, and Social decides in 7.8 |
| May a price differ slightly from the price list? | No tolerance |

## Findings

- **F1 — A line is corrected from the control too**, with the same dialog, and leaves it at once.
- **F2 — The number of a voucher is read in one form when a line is saved** (`numero_de_bon`), so that the search uses an
  index: the invoice shows `BS/26/00012` where the paper says `BS-26-12`.
