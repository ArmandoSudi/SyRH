# Deductions — requirements

Roadmap phase **6.8 Deductions**: the CNSS, the IPR and the union dues of each agent, the employer
share of the CNSS, and the net pay. They join the calculation of
[6.4](../2026-12-15-base-salary/requirements.md) to
[6.7](../2026-12-15-family-allowances/requirements.md).

Branch: `feature/deductions`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-03`: gross pay, social contributions, IPR, other deductions and net pay; the agent's CNSS
    share is zero while the affiliation is pending, then regularised.
  - Section 4.1: the agent's file holds the CNSS affiliation number.
  - Section 7.6: total of deductions = the sum of them; net pay = gains + statutory benefits − total
    of deductions. The taxable base is the base salary alone.
- **Fixed rules** (`missions.md`): CNSS 5 % of the base salary for the agent, the employer share on
  top; IPR at the rate of the bracket the base salary falls in, on the whole of it; union dues 2 % of
  the base salary.
- **Questions**: `Q9` (answered): zero while pending, then regularised. `Q41` (open): the rate of the
  employer share. `Q45` (open): the base before or after the deduction for absence.
- **Already in place**:
  - the pay items CNSS and IPR, found by role; SYN and CNSS-P, « Taux × base » (6.1);
  - the scales: 5 % and 2 % since 1 January 2015; the IPR brackets and the rate of CNSS-P, entered by
    Rémunération (6.2);
  - the base salary and the deduction for absence of each period (6.4).
- **Missing**: SyRH holds no CNSS number, and no record of who is a union member.

## Scope

### In scope **(asked)**

1. **The CNSS number** of each agent and the day the affiliation starts.
2. **CNSS, IPR, « Taux × base » deductions, employer shares and net pay** in the calculation.
3. **The API and « Paie › Calcul »**.
4. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Recovering the CNSS missed while the affiliation was pending **(asked)** | Phase 6.10, from the stored figures |
| « Taux × base » gains and statutory benefits, and the typed items | Phase 6.9 |
| Loans, advances, bank loans | Phases 6.15 and 6.19 |
| The returns to the CNSS, the DGI, the INPP and the ONEM | Phase 6.17 |
| CNSS numbers in the import file | Later, if the ARPTC has them in a file |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### The affiliation

- **D1 — `AffiliationCNSS`**: the agent, the number and the first day of the affiliation. One per
  agent, and one agent per number. The number is trimmed and in capitals: letters, digits, spaces,
  dots, slashes and hyphens, with at least one digit, since the CNSS format is not known. Corrected
  in place, never deleted, audited under `paie`.
- **D2 — Entered by Rémunération and its chef** in their administration page, as the bank accounts
  are. The day is not in the future, and not after the agent's exit.
- **D3 — Pending** means no affiliation on the day read: the 1st of the month, or the first counted day
  in service of an agent not in service on the 1st, as for the family (6.7 D1). An affiliation that
  starts later counts from the next month.

### The base

- **D4 — The base salary really paid (asked).** For each period, the base salary minus its part of the
  deduction for unjustified absence: monthly salary / 26 × days of absence. The base of the month is
  their sum. Sickness and maternity leave it whole. The assumption of `Q45`.
- **D5 — « Total brut » as a base.** An item whose base is « Total brut » applies to the gross total
  minus the same part.

### The deductions

- **D6 — CNSS**: base × the agent's rate; zero while pending.
- **D7 — IPR**: the bracket is the first whose ceiling is not below the base; its rate applies to the
  whole base. 400.00 is in the bracket « up to 400 », 400.01 in the next.
- **D8 — « Taux × base » deductions**: every open item of that mode and of the nature « Retenue », in
  the order of the items. Today only the union dues, taken from every agent.
- **D9 — Read on the 1st of the month**: the open items, their rates and the brackets. A version or an
  item that starts later applies from the next month. The month is never cut for them.
- **D10 — Rounded** to the cent, half up, once per deduction.

### Employer share and net pay

- **D11 — Employer shares**: every open « Taux × base » item of the nature « Cotisation patronale ». They
  are shown, and never deducted. They do not depend on the affiliation.
- **D12 — Total of deductions** = deduction for absence + CNSS + IPR + « Taux × base » deductions.
  **Net pay** = gross total + housing + transport paid − total of deductions. With these rules it is
  never negative.
- **D13 — Never a silent zero.** No open item for the CNSS or the IPR, a deduction without a rate, or
  no IPR bracket: the agent is « À compléter » with the reason. An employer share without a rate stops
  nobody, since it does not change the pay (`Q41`): it shows « taux à renseigner », and has no
  total. A pending affiliation is not a gap: the CNSS is 0.00 and the page says why.

### The page and access

- **D14 — « Paie › Calcul »**: « Retenues » shows the total, with the part for absence below it; « Net à
  payer » replaces « Prestation », which stays in the detail. The page says how many agents have a
  pending affiliation and can list them. The totals add CNSS, IPR, union dues or other items, total of
  deductions, net pay and employer shares.
- **D15 — The detail** gives the CNSS number or « affiliation en cours », the base, then each deduction
  with its rate and amount, the net pay, and the employer shares apart.
- **D16 — Who.** Reading follows 6.4 D14. Nothing is stored. The number of queries stays fixed.

## To confirm with the ARPTC

- **`Q41`** and **`Q45`**, still open.
- **`Q50`**, new: do all the agents pay the union dues, or only the members?
- **`Q51`**, new: while the affiliation is pending, does the ARPTC owe its own share? Is the missed CNSS
  recovered in one month or in several? SyRH computes the employer share for everyone until the answer.

## Findings

- **The calculation of the deductions is in its own file**, `paie/cotisations.py`; `prestation.py`
  keeps the days and the gains.
- **An agent affiliated on the hiring day** pays the CNSS from that month, even when hired after the
  1st (D3). The help text of the date and the guide say it.
- **The employer share in the demo data** has an example rate of 9 %, so « taux à renseigner » is
  covered by tests and not seen in the walkthrough. The migration creates no rate (`Q41`).
- **The numbers are entered one by one.** Until then every agent is pending and pays no CNSS.
- **Migration on the scratch database**: one new table; the items and the scales unchanged; a second
  run had nothing to apply. The demo command gave 20 numbers, then none.
