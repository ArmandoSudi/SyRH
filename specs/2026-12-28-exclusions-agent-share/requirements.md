# Exclusions and agent share — requirements

Roadmap phase **7.10 Exclusions and agent share**: a person may be excluded from medical cover for a time, and the part of
the care left to the agent, if ARPTC sets one, goes to pay. There is no ceiling. It closes Milestone 7.

Branch: `feature/exclusions-agent-share`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-05` (exclusions by agent or beneficiary, no ceiling), `SOC-M-18` (the agent's share, if
  any, sent to pay).
- **Answered**: no ceiling (`Q12`, 2026-11-26). Whether a share is left to the agent is still open.
- **Principle of the circuits** (questions-ouvertes, section 6): the Direction RH approves what touches money, a right or a
  career. Withdrawing medical cover touches a right.
- **Already in place**: the rules of a voucher (7.3), its review (7.5), the amounts admitted (7.8), « Éléments du mois »
  (6.8).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: dated exclusions and their circuit; the refusal of the vouchers; a rate for the agent's share, its calculation and
its transfer to the month's pay.

Out of scope: an exclusion of one kind of care or one provider (`Q73`); a different rate by care or by grade (`Q12`); a
schedule for a large share: Rémunération corrects the entry.

## Decisions

### Exclusions

- **D1 — Who**: the agent alone, one wife, one child, or **the agent and the whole family**.
- **D2 — When**: from a first day, to a last day or without end. Always with a reason.
- **D3 — Circuit** **(recommended)**: entered by Social, validated by the chef, approved by the Direction RH. It counts once
  approved. The rule of the approval can be changed, as for every kind.
- **D4 — An exclusion never changes.** A rejected one is entered again. A validated one can only be given a last day, or an
  earlier one, by Social, at once: it gives a right back.
- **D5 — Effect**: no voucher for that person on those days, an emergency included, with the reason « Exclusion de la prise
  en charge ». A voucher issued before an exclusion ends the day before it. Those already issued are « À revoir ».
- **D6 — Two exclusions of the same person never overlap**, those rejected aside.

### The agent's share

- **D7 — One rate** **(recommended)**: the parameter « Soins : quote-part de l'agent », in percent of the amount admitted.
  **No value, no share**: nothing changes until ARPTC decides (`Q12`).
- **D8 — ARPTC pays the provider in full**, then recovers the share. The rate is the one of the month of the invoice, kept
  with it at its submission.
- **D9 — The share of an agent** covers the family's care in a validated invoice, rounded once by invoice. A line without
  a voucher of the patient leaves no share.
- **D10 — « Éléments du mois »** gains « Quotes-parts des soins »: the shares not yet taken, by agent, with **neither the
  care, the patient nor the provider**, which Rémunération must not see. Taking them creates one entry by agent, under a
  deduction Rémunération chooses.
- **D11 — A share is taken once.** Removing its entry puts it back among those to take.
- **D12 — A share in CDF** needs the rate of the day, typed by Rémunération and written in the reason of the entry.
- **D13 — An agent without a day of service in the month**, or who already has an entry of that deduction, is named and left
  for later.

## Open points

`Q12` (rest) and `Q73`, a new question. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| Is part of the care left to the agent, and at what rate? | None: the parameter is empty |
| Who may be excluded, for what reasons, and from which care? | Any person covered, from all care, with a free reason |
