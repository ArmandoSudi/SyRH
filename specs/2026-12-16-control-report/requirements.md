# Control report — requirements

Roadmap phase **6.12 Control report** (« État de contrôle »): each agent's pay compared with the month before,
item by item, every difference linked to its cause. A difference without a recorded cause stops the closing until
it is corrected or justified in writing.

Branch: `feature/control-report`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**, section 7.3: `REM-12` (comparison agent by agent, item by item), `REM-13` (each difference
  linked to its event), `REM-14` (an unexplained one blocks the closing), `REM-15` (entries, exits, payroll total),
  `REM-16` (filters, PDF and Excel), `REM-17` (any two periods).
- **`docs/questions-ouvertes.md`**, table of the circuits: the chef and the Direction RH approve the pay on this
  report.
- **Already in place** (6.10): `BulletinPaie` and `LigneBulletin` keep what each closed month paid, and « Calcul »
  computes the month in progress with the same lines.
- **Missing**: nothing compares two months. Nothing shows that a file was altered after a month was closed.

## Scope

### In scope **(asked)**

1. **The comparison** of a month with the one before, or with any earlier month that has figures.
2. **The causes** of each difference, and the anomalies.
3. **The justifications**, and the closing refused without them.
4. **The report saved with the closing**, for the chef and the Direction RH.
5. **Entries, exits and totals**; filters by unit, cause and amount; PDF and Excel.
6. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Paying what a late promotion owes for the past months | Phase 6.14. The report only says the event was recorded late |
| The amount of each cause, when an item has several | Not planned: the split would be arbitrary. The item names them all |
| The employer's share | Not in the report: it changes no salary. Phase 6.17 |
| Loans as a cause | Phases 6.15 and 6.19 add theirs. A loan typed in « Éléments du mois » is a typed item |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules,
each in one place in the code.

### What is compared

- **D1 — The reference is the month just before**, with its saved figures, submitted or closed. A month whose
  predecessor has none (the first month paid with SyRH, or one closed before 6.10) has no report and is not blocked.
- **D2 — Any earlier month with figures** can be chosen instead (`REM-17`). Its anomalies are shown, and neither
  block nor take a justification.
- **D3 — The same lines on both sides.** The month in progress is turned into the payslips it would save, then
  compared as saved ones are. Items are matched by role, else by code: an item replaced at a date stays one item.
- **D4 — The effect on the net pay** is shown for each item: a higher deduction is negative. The effects of an
  agent add up to the difference of their net pay.
- **D5 — Only agents with a difference are listed**; the others are counted. An agent « À compléter » is named and
  not compared.

### The causes

- **D6 — The causes** (`REM-13`):

  | Cause | What changed |
  | --- | --- |
  | Entrée, Sortie | The agent is paid in one of the two months only |
  | Jours en service | Hired, gone, suspended or back during one of the months |
  | Changement de grade | Promotion or any new classification |
  | Annuité | One more completed year |
  | Dépendants | The wife or the number of children |
  | Absence injustifiée; Maladie ou maternité | The days of each |
  | Heures supplémentaires; Intérim; Retenue sur décision | Their hours, days or rate |
  | Prime de scolarité | Paid in one of the two months only |
  | Affiliation CNSS; Rattrapage CNSS | The number entered; the past months withheld |
  | Élément saisi | An entry of « Éléments du mois », with its reason |
  | Barème; Rubrique; Paramètre | A new version, an item opened or closed, a general parameter |
  | Arrondi | 0.05 USD at most, with no other cause |
  | Sans cause trouvée | Anything else |

- **D7 — An item has every cause that changed something it is computed from.** The CNSS, the IPR and the union dues
  take those of the base salary and of the absence; a rate of the gross total takes those of the gains.
- **D8 — Each cause says what it saw**: « Grade GA → GB, promotion au 01/12/2026 ». It names no dependant, no
  reason of exit and no sanction: Rémunération does not read them (`SOC-M-20`, variable items D20).

### The anomalies

- **D9 — A file altered after the reference month.** The days in service, the grade, the seniority, the dependants
  and the affiliation come from files that can change afterwards. The reference month is read again in today's
  files:
  - it gives what was saved: the difference comes from a dated event, and is explained;
  - it gives something else, and a validated event was recorded since: explained, « enregistré après la paie de
    novembre 2026 »;
  - it gives something else, and nothing was recorded: **anomaly**. For example a hiring date corrected by hand.
- **D10 — « Sans cause trouvée » is an anomaly** too.
- **D11 — One anomaly per agent and cause**, not per item: a grade changes six items and is justified once.

### The justification

- **D12 — Written by Rémunération or its chef**, 10 to 500 characters, until the closing is submitted. It can be
  corrected or withdrawn, and every change is in the audit log.
- **D13 — It holds for what it describes.** If the anomaly changes afterwards, its justification no longer counts
  and must be written again.
- **D14 — The closing is refused (asked)** while an anomaly is not justified; the refusal gives the number and the
  first matricules. « Soumettre la clôture » shows it before confirming.

### What is kept

- **D15 — The report is saved with the closing (asked)**, justifications included, and never changes. The chef and
  the Direction RH read what was submitted. A closing already in the circuit at the migration has none: its report
  is computed when it is read.
- **D16 — Read by whoever reads « Calcul »**: Rémunération, its chef, the Direction RH.

### Filters and files

- **D17 — Filters** (`REM-16`): unit, with those under it; cause, or the anomalies; smallest difference of net pay,
  in absolute value. The totals of the month do not follow them.
- **D18 — The PDF and the Excel file** hold the rows of the filters, and name the filters. The PDF is A4 landscape
  and carries « PROVISOIRE » in its title until the month is closed.
- **D19 — The number of queries is fixed**, whatever the number of agents.

## To confirm with the ARPTC

- **`Q60` — Late events.** A promotion recorded after the month it applies to is explained by its decision. Must
  Rémunération justify it in writing all the same? Which layout does the current « état de contrôle » have?

## Risks

- **The first real months may have many anomalies**, while files are being corrected. Each is a file changed
  without a decision, which is what the report must show.
- **The causes follow the calculation.** A phase that adds something to the pay must add its cause (6.14 to 6.16,
  6.19). Forgotten, it shows as « Sans cause trouvée », never as explained.

## Findings

- **Nothing to explain by hand in the demo months**: over October 2026 to January 2027, every difference finds its
  cause in the files. The only anomaly is the one the demo data make, a hiring date corrected after a closing.
- **Volume**, 502 agents with a difference: 1.8 s for the report of the month in progress, 2.5 s for the submission,
  0.02 s for the saved report, under 1 s for each file. The differences add up to that of the totals, to the cent.
- **The font of SyRH has no arrow.** The PDF of the report draws « → » with a font every PDF reader has.
- **An agent stays on one page of the PDF**, unless their row is taller than a page.
- **An agent of Rémunération can justify a difference of their own pay.** Nothing refuses it: the chef and the
  Direction RH read every justification, with its author, before approving.
- **Agents recorded late with a date in a closed month** are anomalies when their entry did not go through the
  circuit, as an import would do. To keep in mind for the data import.
