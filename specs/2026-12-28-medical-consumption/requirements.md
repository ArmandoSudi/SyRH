# Medical consumption reports — requirements

Roadmap phase **7.9 Medical consumption reports**: what the care cost ARPTC, by agent, beneficiary, provider and month.

Branch: `feature/medical-consumption`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-17` (consumption by agent, beneficiary, hospital and period).
- **Circuit** (questions-ouvertes, section 6): a validated invoice becomes a medical expense of its month.
- **Already in place**: the amounts admitted, kept on the lines of the validated invoices (7.8).
- **What comes next**: 9.3 shows the medical spend on the dashboard, from the same reading.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: a tab « Consommation » in Social, its four readings, its filters, and its Excel file.

Out of scope: a budget or a ceiling (`Q12`: there is none); a PDF and other groupings (9.2); care without an invoice.

## Decisions

- **D1 — Only validated invoices count**, for the amounts they admit. An invoice waiting for its validation is no expense.
- **D2 — The period is in months, those of the invoices** **(recommended)**, so that a month's total is what its invoices
  make ARPTC pay. From January to this month at first.
- **D3 — Four readings**: by agent, by beneficiary, by provider, by month. Each row gives the vouchers, the acts and the
  amount in each currency. USD and CDF are never added together.
- **D4 — An agent's row counts the whole family**; opening it gives the beneficiaries of that agent.
- **D5 — A line admitted by decision without a voucher, or with somebody else's**, belongs to no agent: « Sans bon
  rattaché », last. It still counts for its provider and its month.
- **D6 — An invoice whose total is below its lines** makes ARPTC pay less than the lines admit. The difference is
  « Réductions des factures », beside the total, and is taken off the provider and the month. It belongs to no agent.
- **D7 — Excel**: the reading on screen, whole, and a sheet with every act behind it.
- **D8 — Rights**: Social, its chef and the Direction RH. Nobody else: it says who was cared for.

## Open points

None.
