# Retroactive adjustments — requirements

Roadmap phase **6.14 Retroactive adjustments** (« Rappels »): what a late decision changes in the months already
closed is paid, or withheld, with the month in progress.

Branch: `feature/retroactive-adjustments`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**, section 7.3: `REM-06` (compute the adjustments that a retroactive decision creates), `REM-10`
  (a closed pay never changes; a correction goes through the next month), `REM-13` (« rappel » is a cause of the
  control report).
- **Already in place**: the saved payslip of each closed month (6.10), the calculation of any month from today's files,
  the corrections of earlier months in the monthly statement (5.5, 5.6, shown since 6.9), the causes of a difference
  and the anomalies (6.12).
- **Missing**: nothing pays the difference. A promotion validated in December from 1 November is paid from December;
  November stays short.

## Scope

### In scope **(asked)**

1. **The adjustments**: each closed month computed again with today's files, and the difference, item by item.
2. **Their payment** with the month in progress, each line naming its month.
3. **What the agent owes**, withheld as far as the net pay allows; the rest waits for the next pay.
4. **The control report**: a change without a validated decision is justified before the closing.
5. **Payslip PDF, « Calcul », « État de contrôle »**; demo data, user guide and wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| An agent no longer in service | Named in « Calcul » with the amount; paid or recovered by the final settlement (6.16) |
| A month closed without figures, or paid before SyRH | Typed in « Éléments du mois » |
| Correcting an entry of « Éléments du mois » of a closed month | A new entry in the month in progress |
| Spreading what an agent owes over a chosen number of months | `Q62` |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules, each
in one place in the code.

### What is due

- **D1 — Month by month (asked).** A closed month is computed again in full with today's files, scales and items. Due =
  what it gives now − what was paid for it: its payslip, and the adjustments already paid for that month.
- **D2 — With that month's rules (asked).** The CNSS, the IPR and the union dues are those of the month concerned. A
  large adjustment never moves the month in progress into a higher IPR bracket.
- **D3 — Item by item.** An item has one line per month, signed: plus when it is too low, minus when it is too high.
  It keeps its nature, so a deduction withheld in excess comes back as a negative deduction. The employer's share is
  adjusted too, without effect on the net pay.
- **D4 — Which months**: every closed month with saved figures, however old.
- **D5 — Absences and overtime come from the statements only**: the closed month's, and the corrections of those
  validated since, that of the month in progress included. Until that one is validated, its corrections are not in the
  simulation. A month before the first statement reads the files (6.9 D5).
- **D6 — An agent missing from a closed month**, recorded late, is paid the whole month. One paid while no longer in
  service owes it.
- **D7 — The first month not closed only** has adjustments. A month opened ahead of it has none until it is closed.
- **D8 — A closed month that can no longer be computed** for an agent (no grade, for example) makes them
  « À compléter », with the month in the reason: an adjustment is never skipped silently.

### The CNSS pending

- **D9 — A month paid while the affiliation was pending** keeps its catch-up (6.10 D15): base and rate as saved. The
  adjustment only adds the CNSS of the difference. While the affiliation is still pending, it withholds none: the new
  base is saved as pending, and the catch-up uses it.

### What the agent owes

- **D10 — As far as the net pay allows (asked).** The month's pay, its adjustments and what was left over are added up.
  If the result is below zero, the net pay is zero and the rest, the « trop-perçu », waits for the next pay.
- **D11 — A « Trop-perçu » item** (code `TRP`, deduction) carries it: a negative line on the payslip that postpones it, a
  positive one on the payslips that withhold it. What remains is the sum of its lines.
- **D12 — Before the CNSS catch-up**, which takes whole months from what is left (6.10 D19). Deductions that exceed the
  month's own pay still make the agent « À compléter » (6.21 D23): only adjustments are postponed.

### The payslip

- **D13 — Saved with the closing**, like the other lines, with how the closed month was computed this time: the next
  adjustment of that month starts from there. A rejected closing counts for nothing.
- **D14 — The gross total, the benefits and the deductions include them.** The base of the month's contributions
  does not, nor do the items that are a rate of the gross total.
- **D15 — On the payslip**: « Rappel, Salaire de base, novembre 2026 » / « Adjustment, … », after the month's own line.

### The control report

- **D16 — Two causes more**: « Rappel », with the months and, for each, what changed and the event recorded since
  (« Novembre 2026 : Grade GA → GB, promotion au 01/11/2026 »); « Trop-perçu », postponed or withheld.
- **D17 — An anomaly without a validated event (asked)**, by the rule of 6.12 D9: a file altered by hand. It is
  justified once, with the cause « Rappel »: the other causes of the agent say « réglé par un rappel » and no longer ask
  for a justification when the altered month is adjusted.

### The pages and access

- **D18 — « Calcul »** gives a « Rappels » total, and for the agent the months, the lines, the causes, and the
  trop-perçu: before, withheld, left. It names the agents no longer in service with an amount due or owed.
- **D19 — Who**: nothing new. Whoever reads « Calcul » reads them; nobody types or removes an adjustment.

### Speed

- **D20 — Only what may have changed is computed again**: the agents with a row created, changed or validated since the
  last closing, or a correction in a statement since; everyone when a scale, an item, a parameter or a public holiday
  changed. Nothing changed, nothing computed.
- **D21 — The number of queries** depends on the number of months to compute again, not on that of agents.

## Findings

- **Demo month of December 2026**: four agents adjusted, +159.06 USD in all: a promotion decided late (+134.10), a
  hiring date corrected by hand (+10.00 for each closed month, to justify), an absence recorded late (−42.05), and
  an absence cancelled with overtime recorded late (+47.01). The last two wait for the month's statement. The
  payslips give the net pay of « Calcul »; January has no adjustment left.
- **Volume**, 500 agents and six closed months: « Calcul » in 0.8 s with nothing changed, 1.7 s with 20 late
  promotions, 6.6 s with a scale dated six months back. The submission of that month, with 2 990 adjustments, takes
  11.7 s.
- **Migration**: the 680 payslip lines and the details of the scratch database are unchanged. Its next month found by
  itself the two corrections of its statement that were never paid.
- **A month adjusted may cross an IPR bracket**: the rate then applies to the whole base of that month, so the IPR
  of the adjustment is more than the rate × the difference, and its line has no base.
- **A change saved up to ten minutes before the last closing** is looked at again, in case it was saved during the
  calculation. It costs time, never an amount.
- **Vitest sometimes reports « 1 error »** with every test passed: a timer of PrimeVue's tabs fires after
  `ValidationsView.spec.ts` has ended. This phase does not touch that file.

## To confirm with the ARPTC

- **`Q62` — Adjustments.** Is what an agent owes withheld at once, or over several months, and up to which share of the
  pay? Is the IPR of an adjustment that of the month concerned, or of the month of payment? Is there a limit to how far
  back an adjustment goes?

## Risks

- **An agent can receive nothing for a month** (D10). « Calcul » shows it before the submission, the chef and the
  Direction RH read it in the control report, and `Q62` can set a limit.
- **The first closing after this phase** settles every difference accumulated since the first month with figures. Read
  « Calcul » and the control report with care that month.
- **A later change of the calculation itself would be taken for an adjustment.** A phase that changes how a closed
  month is computed must keep the old rule for it.
- **A retroactive scale** computes every closed month since its date for everyone: the volume check measures it.
