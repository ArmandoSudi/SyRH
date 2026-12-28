# Payslip PDF — requirements

Roadmap phase **6.11 Payslip PDF**: a bilingual French / English payslip on one A4 page, in PDF, for one agent or
for the whole staff. It prints the figures saved when the closing of the month was submitted, and computes none.

Branch: `feature/payslip-pdf`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**, section 7.6:
  - `REM-29`: print the payslip on the ARPTC's model, for one agent or in a batch for the whole staff, in PDF.
  - `REM-30`: only the items of the month that are not zero, in an order that can be set.
  - `REM-31`: print the payslip of a closed month again identically, even if the scales or the agent's file have
    changed since.
- **Already in place** (6.10):
  - `BulletinPaie`, who the agent was and the totals, and `LigneBulletin`, the lines in the order of the items,
    with their French and English labels. Neither can change;
  - a closing is the month's figures while it is submitted or validated (`fait_foi`);
  - « Paie › Calcul » and « Paie › Périodes » show the saved months.
- **Missing**:
  - a PDF library (`tech-stack.md`, decisions not yet taken);
  - the ARPTC's address, which SyRH holds nowhere;
  - the civil status: SyRH knows only a validated wife;
  - the number of days in a month of pay, a dated parameter (26) that the saved figures do not keep. The daily
    rate needs it.
- **The logo** was given by the product owner on 2026-12-16:
  [`logo-arptc.jpg`](../../backend/apps/paie/gabarits/logo-arptc.jpg), 1448 × 889 pixels on a white background. The
  full name of the ARPTC is part of the picture.

## Scope

### In scope **(asked)**

1. **The payslip page**, with the ARPTC's logo.
2. **One agent or the whole staff**, the whole staff in a single PDF.
3. **Official or provisional**: official once the month is closed, marked provisional while the closing is in the
   circuit.
4. **The header settings**: address and logo, dated, kept by Rémunération.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| A payslip of a simulation, or of a rejected submission **(asked)** | Not planned: « Calcul » shows the simulation |
| A payslip of a month closed before 6.10 | None: the month has no figures |
| Sending the payslips by email (`REM-18`) | Phase 6.20, with the same PDF |
| The payslip corrected for an earlier month | Phase 6.14, which pays the difference in a later month |
| The final settlement of an agent who leaves | Phase 6.16 |
| Choosing the layout or the wording in SyRH | Not planned; templates of other documents are phase 9.1 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-16. The others are working rules,
each in one place in the code.

### Which months

- **D1 — Closed: official. In the circuit: provisional (asked).** A provisional payslip carries « PROVISOIRE /
  PROVISIONAL » across the page, behind the figures, and the same word in its title and its file name. After a
  rejection there is none.
- **D2 — From the saved rows only.** The page reads `BulletinPaie`, `LigneBulletin` and the closing: not the JSON of
  « Calcul », the calculation, the scales or the agent's file.
- **D3 — Made at each request, not stored.** Printed again, a closed month gives the same content, except for the
  print date that the cahier asks for (`REM-31`).

### The page

- **D4 — One A4 page, upright**, in the order of section 7.6, every fixed word in French and in English:

  | Zone | Content |
  | --- | --- |
  | Header | Logo; « Direction des Ressources humaines / Human Resources Department »; address; « Bulletin de paie / Pay slip »; month of pay; print date |
  | Identification | Name, matricule, CNSS number or « en cours / pending », classification (grade and échelon), function, hiring date, years of seniority, civil status, dependent children |
  | Gains / Earnings | A line per gain, then the gross total |
  | Retenues / Deductions | A line per deduction, the taxable base, then the total |
  | Avantages légaux / Legal benefits | Housing, transport and the added benefits, then the total |
  | Net à payer / Net pay | Gross total + benefits − deductions, in USD |
  | Footer | Agent's signature for receipt, date, stamp of the employer |

- **D5 — The logo, as given**: its own colours and proportions, 45 mm wide at the top left. It already holds the
  name of the ARPTC, so the header does not write it a second time. The name is in the properties of the PDF.
- **D6 — Columns**: description in both languages, days or quantity, rate, amount. The rate says what was saved:
  - days: the daily rate, which is the monthly amount over the days of a month of pay, with 4 decimals;
  - a quantity: the rate per unit; a contribution: the base and the rate in percent;
  - overtime: the hours, the band and its increase in percent.

  The amount is always the saved one. It is never computed again from the rate.
- **D7 — The days of a month of pay are saved with the closing** from now on. The migration fills them, from the
  parameter in force on the first of the month, for the closings that have figures.
- **D8 — Only the saved lines, in their saved order** (`REM-30`). A pending CNSS prints at 0.00 with « en cours /
  pending ». A CNSS caught up names its month.
- **D9 — The taxable base** is the saved base of the contributions, after the CNSS. It is for information and
  enters no total.
- **D10 — The employer's share is not printed**: section 7.6 does not have it.
- **D11 — Civil status**: « Marié / Married » when the saved payslip counts a wife, and no line otherwise **(asked)**.
  SyRH cannot say that an agent is single, nor that a female agent is married.
- **D12 — Nothing of a sanction** but the item, the days and the amount, as everywhere in the pay. No dependant is
  named.
- **D13 — Always one page, as far as it can be read.** With many lines, the rows tighten, down to a text of 7
  points. Beyond that a second page repeats the header, rather than losing a line.
- **D14 — Figures as in SyRH**: « 1 021,80 », dates as `31/10/2026`, months in both languages. Function and grade are
  in French only, as in the reference data.
- **D15 — Plus Jakarta Sans, inside the PDF**: two font files (regular and bold) and their licence are in the
  repository. The PDF reads the same on any computer.

### The header settings

- **D16 — « Paie › En-tête du bulletin »**: versions from an effective date, with the address (up to four lines) and,
  if needed, another logo. Without another logo, the one given on 2026-12-16 prints.
- **D17 — Which version**: the one in force on the last day of the month paid. For a month before the first
  version, the first one. Without any version, the logo prints without an address.
- **D18 — A closed month locks its header** (`REM-31`): a version that a closed month prints can no longer be
  corrected, and a new one starts after the last closed month. Only the first version may start earlier.
- **D19 — A preview before saving**: a specimen payslip with the address and logo being entered, an invented agent
  and invented figures, marked « SPÉCIMEN ». It saves nothing.
- **D20 — Another logo**: PNG or JPEG, recognised from its first bytes, 1 MB and 4000 pixels a side at most. It goes
  through the encrypted storage. Versions are never deleted and every write is audited under `paie`.

### API, screens and access

- **D21 — Addresses**: `/api/paie/bulletins/?mois=` for the whole staff and `/api/paie/bulletins/<agent>/?mois=` for
  one agent. A month without a payslip is refused with the reason; an agent not paid that month gives `404`. The
  answers are `private, no-store`.
- **D22 — The whole staff**: one PDF, a payslip per agent, by unit then by name, to hand them out. The bookmarks of
  the PDF give the agents.
- **D23 — File names** hold no name of a person: `bulletin-2026-10-AR-0001-25.pdf`, `bulletins-2026-10.pdf`, with
  `-provisoire` at the end for a provisional one.
- **D24 — Buttons**: « Bulletin » on each agent of a saved month in « Calcul » and in the agent's detail; « Bulletins
  de paie » for the whole staff in « Calcul » and on the month in « Périodes ». A live month has none.
- **D25 — Who prints**: whoever reads « Calcul » (Rémunération, its chef, the Direction RH).
- **D26 — Who keeps the header**: Rémunération and its chef. The Direction RH reads it.
- **D27 — The number of queries is fixed**, whatever the number of agents.

### The library

- **D28 — ReportLab (asked)**, open-source (BSD). It is written in Python and installs with `uv`, with no tool to
  add on the server.
  `apps/paie/bulletin_pdf.py` draws the page from plain values: the API, the specimen, and 6.20 later, use it.

## To confirm with the ARPTC

Two questions to add to `docs/questions-ouvertes.md`:

- **`Q58` — Civil status.** Must SyRH record the civil status of every agent (single, married, divorced,
  widowed)? On which proof for a female agent?
- **`Q59` — Header and stamp of the payslip.** Which address prints? Is the stamp applied by hand, or printed as a
  picture? Are the English terms those of the current payslip?

## Risks

- **The current paper payslip is not in the repository.** The layout follows section 7.6, not the paper itself.
  The user guide shows a sample for Rémunération to compare.
- **The address is not known.** Until Rémunération enters it, the payslips print without one. The first version
  entered then applies to the months already closed (D17), and cannot be corrected for them (D18): hence the
  preview.
- **A later change of the layout** in the code applies to the old months too: their content stays, not their look.
- **A PDF leaves SyRH.** Once downloaded, the file of the whole staff is protected only by the computer it is on.

## Findings

From the checks of `validation.md`, 16 December 2026:

- **With 501 agents**, on the development machine: the PDF of the whole staff takes 3.3 s and weighs 1.8 MB; the
  payslip of one agent takes 0.1 s. The 501 net pays read in the PDF add up to the total of the month.
- **The migration** leaves the saved payslips as they were, gives 26 days to the closings with figures and none to
  the one without. The payslips of the months closed before it print.
- **The figures of a payslip are those of « Calcul »**, line by line, for an agent with seven children. Renaming the
  agent afterwards changes nothing in the text of their payslip.
- **The slanted mark** « PROVISOIRE » is not found by every tool that reads the text of a PDF: the file name says it too.
- **A two-thread test** of the closing runs on an emptied database, where the days of a month of pay are missing: it
  now enters them. In use the calculation already needs this parameter, so nothing changes.
