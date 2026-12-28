# Typed items and bonuses — requirements

Roadmap phase **6.21 Typed items and bonuses**: every pay item that Rémunération adds in « Rubriques » is
paid or withheld, whatever its mode: an amount or a quantity typed for the month, a rate, or an amount per
grade. It completes the calculation of [6.4](../2026-12-15-base-salary/requirements.md) to
[6.9](../2026-12-15-variable-items/requirements.md), before the payroll run (6.10) stores it.

Branch: `feature/typed-items`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-01`: pay items are set up without development: label, nature, base, formula.
  - `REM-07`: periodic bonuses (gratification, thirteenth month, end of year).
  - `REM-24`: a component depends on the grade, and a new grade applies from its date.
  - Section 7.6: « les autres gains du mois » and « autres retenues du mois », one line each with its
    quantity, rate and amount.
- **Fixed rules** (`missions.md`): CNSS, IPR and union dues apply to the base salary only; pay is in USD
  only; who enters does not validate.
- **Question**: `Q10` (answered): the items are managed in the system, which lets the ARPTC add some.
- **Already in place**:
  - the items, with a nature, a mode, a base, an order and dates (6.1);
  - the scales: an amount per grade for « Barème par grade », a rate for « Taux × base » (6.2). A version per
    grade must hold every open grade;
  - the « Taux × base » deductions and employer shares, read on the 1st of the month (6.8);
  - `periodes.verifier_modifiable()`, the lock of a month submitted or closed (6.3).
- **Missing**: an item « Barème par grade », « Quantité × taux » or « Montant saisi », and a « Taux × base »
  gain or benefit, can be created today and **pay nothing, without a word**.

## Scope

### In scope **(asked)**

1. **Items per grade** and **« Taux × base » gains and benefits**, computed without typing.
2. **Typed items**: « Montant saisi » and « Quantité × taux », entered for one month.
3. **The page « Paie › Éléments du mois »**, and these items in « Calcul ».
4. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Bonuses of a distinction, in Congolese francs **(asked)** | After `Q55`. Until then, Rémunération can type one in USD |
| Advances, loans and repayments over several months | Phase 6.15. One advance can be typed with the item `AVA` |
| Items typed once and repeated each month, or copied from the month before | Later, if Rémunération asks |
| Import of typed items from Excel | Later, if Rémunération asks |
| A formula for a thirteenth month (average, prorata of the year) | Later. An item per grade opened for one month covers a flat bonus |
| Storing the results | Phase 6.10 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15. The others are
working rules, each in one place in the code.

### Which items

- **D1 — Every open item counts.** The mode says how the amount is found and the nature says where it goes.
  Every mode works with every nature, so no item is left out in silence:

  | Nature | Effect |
  | --- | --- |
  | Gain | Enters the gross total |
  | Avantage légal | Added to the net pay, outside the gross total |
  | Retenue | Enters the total of deductions |
  | Cotisation patronale | Shown, never taken from the agent |

- **D2 — Loans still wait.** The roles « Remboursement de prêt » and « Retenue pour prêt bancaire » stay
  without effect until 6.15 and 6.19.

### Items per grade

- **D3 — The amount** is the scale's amount for the grade held each day, for the days of the month when the
  item is open. The days follow the rule of interims (6.9 D12): all the agent's counted days in service
  give the days due, so a full month gives exactly the scale's amount. Otherwise the days counted, at most the
  days due minus one, and at least one.
- **D4 — Days with the same amount form one line**, rounded once, as for interims (6.9 D14). The salary's
  periods do not change.
- **D5 — Absences do not reduce it**, as for the housing and the seniority bonus.
- **D6 — Zero means not concerned.** A grade at 0 in the scale gives no line. This is how an item is kept for
  some grades.
- **D7 — A bonus paid once** is an item open for one month only: opened on 1 December, closed on 1 January.

### « Taux × base » items

- **D8 — Read on the 1st of the month**, the item and its rate, as for the deductions (6.8 D9).
- **D9 — « Salaire de base »** is the base salary really paid: less the unjustified absence (6.8 D4).
- **D10 — « Total brut »**, for a gain, is the gross total without the gains that are themselves a rate of
  the gross total, less the part of the base salary lost to absence (6.8 D5). Two such gains therefore never
  count each other, whatever their order.
- **D11 — « Total brut », for every other nature**, is the complete gross total, less the same part. A new gain
  therefore raises a deduction on « Total brut ».

### Typed items

- **D12 — An entry** is an item, an agent and a month of pay, with an amount (« Montant saisi ») or a quantity
  and a unit rate in USD (« Quantité × taux »), and a reason of at least 3 characters. One entry per agent,
  item and month: a second one is refused, and the first is corrected.
- **D13 — Values.** Amount, quantity and unit rate are above zero, with two decimals at most. To take back a
  gain, use an item of nature « Retenue ».
- **D14 — The amount is paid as typed**: no prorata for days or absences. Quantity × rate is rounded once to the
  cent, half up.
- **D15 — Only for an item open on the 1st of the month**, and for an agent with a counted day in service in
  the month.
- **D16 — Only in a month « En cours »** whose closing is not submitted: every write goes through
  `periodes.verifier_modifiable()`. A rejected closing opens the entries again.
- **D17 — Several agents at once.** One form enters the same values for several agents, all or none. A refusal
  names the agents concerned.
- **D18 — Removed for good** until the closing is submitted, and kept in the audit log, as the school bonus is.
- **D19 — No circuit of their own.** The entries are validated with the month: Rémunération enters, its chef
  validates the closing and the Direction RH approves it. Both can read the entries first.
- **D20 — An item with entries keeps its nature, mode and base** (6.1 D8). Its labels and order can still be
  corrected.

### Totals and gaps

- **D21 — The bases of CNSS, IPR and union dues do not change**: the base salary only. The tags « Imposable »
  and « Cotisable » have no effect on an added item, and the form of « Rubriques » says so, until `Q56`.
- **D22 — The deduction by decision keeps its limit** (6.9 D17): the typed deductions do not reduce it.
- **D23 — Never below zero, never cut in silence.** When the deductions exceed the pay, the agent is « À
  compléter » and the reason gives the excess in USD. SyRH does not choose which deduction to reduce.
- **D24 — Never a silent zero.** An open item per grade without an amount for the agent's grade, a « Taux ×
  base » gain, benefit or deduction without a rate, or an entry whose item is no longer open on the 1st, makes
  the agent « À compléter » with the reason. An employer share without a value stops nobody (6.8 D13).
- **D25 — An agent who loses their last day in service** after the entry, for example by an exit entered late:
  « Calcul » names them with the item and the amount, as for overtime (6.9 D7).

### The pages and access

- **D26 — « Paie › Éléments du mois »**, between « Calcul » and « Rubriques ». For a month: the entries with
  agent, item, quantity, rate, amount and reason, a search, a filter by item, and the total of each item. Add,
  correct and remove in a month that takes changes; otherwise the page says why it does not.
- **D27 — « Calcul »**:
  - « Variables » adds the other gains, shown below the sum;
  - « Logement » and « Transport » become one column, « Avantages », with the transport withheld and the other
    benefits below the sum, so that the table still fits at 1280 pixels;
  - « Retenues » tells the part of the added deductions;
  - the totals give one amount per added item.
- **D28 — The detail** gives each added item in the order of the items: days, quantity or base, rate, amount,
  and the reason of an entry.
- **D29 — Who.** A new right, « Saisir les éléments de paie du mois »: Rémunération and its chef. The Direction
  RH reads. Every other profile has no access. Writes are audited under `paie`.
- **D30 — Nothing stored but the entries.** The calculation stays live, with a fixed number of queries.

## To confirm with the ARPTC

- **`Q56`**, new: are the bonuses added by Rémunération subject to the CNSS and the IPR? The fixed rule says the
  base salary only.
- **`Q57`**, new: is a bonus per grade reduced by unjustified absences, or for an agent hired or gone in the
  month?
- **`Q55`**, still open: the bonuses of the distinctions.

## Risks

- **An item already open without a scale** makes every agent « À compléter » from the installation, since it
  now counts (D1, D24). The release notes say to check « Rubriques » and « Barèmes » first.
- **`Q56` can change the net pay** of every agent with a bonus. The bases stay in one place, `cotisations.py`.
- **The entries are typed by hand.** The only control before the closing is the list and its totals; the
  comparison with the month before comes in 6.12.

## Findings

Noted while building, 2026-12-16:

- **The writes are in `saisies.py`**, not in `elements.py`: the calculation imports the second, and the API the
  first.
- **« Avantages » replaces « Logement » and « Transport »** in the table of « Calcul », to stay readable at
  1280 pixels. The detail of an agent still gives each amount.
- **An item per grade stops every agent until it has a scale**: opening one on the scratch database turned 19
  agents « À compléter », and entering its scale brought them back. The guide says to enter it at once.
- **« Imposable » and « Cotisable »** have no effect on an added item (D21): the form says so under each box.
- **The migration** left the net pay of every agent of the scratch database unchanged.
