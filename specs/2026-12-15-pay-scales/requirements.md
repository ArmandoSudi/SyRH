# Pay scales — requirements

Roadmap phase **6.2 Pay scales**: the amounts and rates of the pay items of 6.1, each in dated
versions, so that a legal or internal change applies from its effective date (`REM-04`,
`REM-23`, `REM-24`, `Q7`, `Q11`). The phases 6.4 to 6.10 read them to compute the pay.

Branch: `feature/pay-scales`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-04`: date the scales and rates, to apply a legal change from an effective date.
  - `REM-23`: set each scale with its effective date: base salary, seniority bonus, housing,
    transport, family allowances, school bonus, interim bonus, overtime rates, union dues, CNSS
    and IPR rates.
  - `REM-24`: every salary component depends on the agent's grade: the scale holds an amount per
    grade, and a change of grade applies the new amount from its effective date.
  - `REM-26`: the seniority bonus comes from the years of seniority and a scale by grade.
  - `REM-32`: the school bonus follows a scale by the parent's grade.
- **`docs/questions-ouvertes.md`**: `Q7`, every salary component is set per grade; `Q11`, the
  values are parameters entered in SyRH, not code; `Q40` (family allowances monthly, no cap,
  assumed) and `Q41` (CNSS employer rate, unknown) are open.
- **`missions.md`**, fixed business rules (2026-12-14): IPR on the base salary only, the rate of
  the bracket it falls in applied to the whole of it; union dues 2 % and CNSS 5 % of the base
  salary; family allowances 20 USD per child and 30 USD for the wife. Principles 6 (rules are
  parameters), 7 (traceable), 8 (nothing deleted), 9 (pay read by Rémunération and the Direction
  RH only).
- **Already in place**: the pay items of 6.1 (`paie.RubriquePaie`, mode and role); the grades of
  the classification (`referentiels.Grade`, dated); the overtime rates (`MajorationHeures`, 3.4)
  and `Cle.JOURS_BASE_PAIE` (26 days), which stay where they are.

## Scope

### In scope **(asked)**

1. **Scale versions**: per pay item, values that apply from an effective date until the next
   version.
2. **Four kinds of values**: an amount per grade, a rate, IPR brackets, family allowance amounts.
3. **The fixed rules** (CNSS 5 %, union dues 2 %, family allowances 20 and 30 USD) created by a
   data migration.
4. **The API, the admin and the roles.**
5. **The « Paie › Barèmes » tab**, with a grid to enter a version.
6. **Demo data** for the grade amounts and the IPR brackets, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Computing any item, applying a grade change to an agent | Phases 6.4 to 6.10 |
| A validation circuit for a new version | Not built **(asked)**: audited instead |
| Amounts per échelon | Not built **(asked)**: per grade (`Q7`) |
| Overtime rates, days of a pay month | Already parameters (3.4, `Cle.JOURS_BASE_PAIE`) |
| The ARPTC's real grade amounts and IPR brackets | Entered by Rémunération; demo values only here |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15.

### Versions

- **D1 — A version (asked).** `paie.Bareme`: a pay item and an effective date, never deleted,
  audited under `paie`. It applies from that date until the next version of the same item. One
  version per item and date. The version in force on a day is the latest one on or before it;
  before the first version the item has no value.
- **D2 — Which items take a scale, and which kind.** Read from the item's mode and role (6.1 D4,
  D5):

  | Item | Kind |
  | --- | --- |
  | Mode « Barème par grade »; roles salaire de base, prime d'ancienneté, prime d'intérim, prime de scolarité | Amount per grade |
  | Mode « Taux × base »; role CNSS | Rate |
  | Role IPR | IPR brackets |
  | Role allocations familiales | Amount per child and for the wife |

  Other items take none: « Montant saisi » is entered per month, loans per agent, the absence
  deduction comes from the base salary and transport, overtime from its rates, « Quantité ×
  taux » from the phase that computes it. A version for such an item is refused.
- **D3 — Corrected, not deleted.** A version is corrected in place (its date, its values) until a
  payroll uses it (6.10 adds the check). Nothing is deleted.

### The values

- **D4 — Amount per grade.** One line per grade, in USD, two decimals, zero or more. A version
  must hold every grade open on its effective date, so no grade is left without an amount; a
  grade closed then is refused. The seniority bonus is an amount per year of seniority (`REM-26`).
- **D5 — Rate.** A percentage with two decimals, from 0 to 100. For CNSS it is the agent's share.
- **D6 — IPR brackets.** Ordered lines, each with its upper bound in USD and its rate; the first
  starts at 0, each next one above the previous bound, the last has no bound. The rate of the
  bracket the base salary falls in applies to the whole base salary (fixed rule).
- **D7 — Family allowances.** Two amounts in USD: per dependent child and for the wife.
- **D8 — A lookup for the pay engine.** `valeur_au(rubrique, jour, grade=None)` returns the value
  in force: the amount of that grade, the rate, the brackets or the two amounts. Phases 6.4 to
  6.10 read only this.

### The fixed rules

- **D9 — A data migration (asked)** creates, from 1 January 2015, the versions the fixed rules
  give: CNSS 5 %, union dues (SYN) 2 %, family allowances 20 USD per child and 30 USD for the
  wife. The CNSS employer share waits for `Q41`; the grade amounts and IPR brackets for
  Rémunération. The migration adds a missing version only.

### Pages and access

- **D10 — « Paie › Barèmes ».** A tab after « Rubriques »: each item that takes a scale, with its
  version in force today (effective date and a summary) or « À renseigner ». Opening an item
  shows its versions and the values of the one chosen. « Nouvelle version » opens a grid
  prefilled from the version in force: an effective date, then the grade amounts, the rate, the
  brackets or the two amounts. « Corriger » edits a version the same way.
- **D11 — Who.** Rémunération and its chef enter and correct
  (`paie.view/add/change_bareme`); whoever opens Paie reads; the others get `403`. The changes
  are in the audit log, shown to those who open Paie.

## Findings

- **A version and its lines are saved at once** (`baremes.enregistrer()`), in one transaction:
  the grade amounts and IPR brackets are checked together, and a refusal names the grade or the
  bracket (« Tranche 2 : … ») under the grid it belongs to.
- **The fixed rules come by migration from 1 January 2015** (CNSS 5 %, union dues 2 %, family
  allowances 20/30 USD), only for an item that has no version yet. The CNSS employer share, the
  grade amounts and the IPR brackets stay « À renseigner » until Rémunération enters them.
- **The demo scales** (`create_demo_baremes`) are fictional: a grid on 1 January 2015, raised by
  10 % on 1 January 2025 with the new grade of `create_demo_classification`, and the example IPR
  brackets of the fixed rules (400 USD at 10 %, 800 USD at 12 %, then 15 %).
- **Screenshot numbers collided**: `100-paie-rubriques` (phase 6.1) shared its number with
  another picture. The pay screenshots are now 126 to 128, after the last one.
- **The walkthrough** found the grade code and name run together in the values panel (the
  template dropped the space between them); a margin now separates them.
