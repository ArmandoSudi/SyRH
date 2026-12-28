# Dispute statement and amount payable — requirements

Roadmap phase **7.8 Dispute statement and amount payable**: Social decides on the lines the control contests, submits the
invoice, and SyRH gives the amount to pay and the statement for the provider once it is validated.

Branch: `feature/dispute-statement`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-15` (the amount to pay after the control, sent for validation then payment), `SOC-M-16`
  (the statement of disputes for the hospital).
- **Circuit** (questions-ouvertes, section 6, « Facture hospitalière »): entered by Social, validated by the chef de
  service, approved by the Direction RH **if the amount to pay is above a threshold or contested**. A threshold is a
  parameter. The workflow and its reasons for an approval exist since 2.11.
- **Already in place**: the invoices (7.6), their control (7.7).
- **What comes next**: 7.9 reports the care of the validated invoices only.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: a decision on a line; the submission, validation and approval of an invoice; the amount to pay; the statement in
PDF.

Out of scope: the payment (SyRH does not keep the books) and its date (`Q72`); sending the statement by email; an answer of
the provider to a dispute: it sends another invoice.

## Decisions

- **D1 — Social may decide on a line otherwise than the control (recommended)**: it gives the amount admitted, from zero to
  the amount written, and a reason. The anomalies stay visible. Correcting the line cancels the decision.
- **D2 — The amount to pay** is the sum of the amounts admitted, and never more than the total the provider wrote. What the
  provider wrote and SyRH does not pay is contested: the two always add up to its total.
- **D3 — An invoice is submitted** from its page (« Facture de soins », a new kind of operation, about no agent). It needs
  one line at least.
- **D4 — What was submitted is what is validated.** The amounts and the reasons are kept on the lines at the submission; a
  price list corrected later changes nothing. A rejected invoice is corrected, controlled again and submitted again.
- **D5 — The Direction RH approves too when** an amount is contested; or the amount to pay is above the new parameter
  « Facture de soins : seuil d'approbation », in USD; or the parameter has no value; or the invoice is in CDF, which the
  threshold cannot measure **(recommended)**. The reason is shown to the validators.
- **D6 — An invoice submitted no longer changes**, and a validated one is never cancelled **(recommended)**: its amount may
  be paid.
- **D7 — A contested line can be invoiced again.** A line of a submitted invoice admitted at zero no longer makes its
  voucher « Facturé », nor « Déjà facturé » elsewhere. A submitted line that is paid does, whichever invoice came first.
- **D8 — « Relevé des contestations »**: a PDF on ARPTC's paper, for a validated invoice with an amount contested: each
  contested line with the amounts written, admitted and contested, and the reason, then the totals and two boxes to sign.
  It names nobody but the patient the provider wrote: another patient's or another provider's name is left out.
- **D9 — « Validations »** shows the invoice, its amounts and the reason of an approval, to who opens Social, the author and
  who decides (as for emergencies).
- **D10 — Rights**: Social and its chef decide on the lines and submit; the Direction RH reads, and approves.
- **D11 — Demo**: a second invoice, without dispute, already validated.

## Open points

`Q72`, a new question. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| From what amount does the Direction RH approve an invoice? | No value yet: it approves them all until one is set |
| Must SyRH record the day an invoice is paid? | No |
| Who signs the statement sent to the hospital? | Social's chef de service |

## Findings

- **F1 — A validator opens the invoice from « Validations »**: its name there is a link (`/social?facture=5`).
- **F2 — An emergency's voucher counts from the day of the care**, not of its entry: the demo invoice first got this wrong,
  and the control said so.
