# Payroll registers and statutory returns — requirements

Roadmap phase **6.17 Payroll registers and statutory reports**: the livre de paie, the journal de paie and the summary by
item and by service of a month, and the figures to declare to the CNSS, the DGI, the INPP and the ONEM.

Branch: `feature/registers-and-returns`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**, section 7.4: `REM-19` (livre de paie, journal de paie, summary by item and by service),
  `REM-21` (returns for the CNSS, the DGI, the INPP and the ONEM).
- **Already in place**: `BulletinPaie` and `LigneBulletin` keep what each closing paid (6.10), the adjustments of past
  months (6.14) and the final settlements (6.16). The employer's share of the CNSS is an item, « CNSS-P », whose rate
  the ARPTC has not given (`Q41`).
- **Missing**: no document adds up a month, and nothing tells which items go to which body. The INPP and the ONEM have
  no item. We have none of the official forms.

## Scope

### In scope **(asked)**

1. **Three registers** of a month: livre de paie, journal de paie, summary by item and by service.
2. **Four returns**: CNSS, DGI, INPP, ONEM, as figures to copy onto the official form, in USD.
3. **The items « INPP » and « ONEM »**, whose rates Rémunération enters.
4. **« Paie › États et déclarations »**: each one on the screen, as a PDF and as an Excel file.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| The official forms, their files, Congolese francs | `Q65`, once the ARPTC gives them |
| A register over several months or a year | Not asked. The Excel files add up |
| The accounting entries of the pay | Not in the cahier des charges |
| Interns, day labourers and consultants | They are not paid by this engine |
| Bank loans | Phase 6.19 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-17. The others are working rules.

### Where the figures come from

- **D1 — The saved payslips only**, never a new calculation. A month has its registers as soon as its closing is
  submitted. Before that, after a rejection, or when it was closed before 6.10, they are refused with the reason the
  payslips give.
- **D2 — « PROVISOIRE »** is in the title and in the name of the file until the closing is approved.
- **D3 — The totals are those of the closing**, to the cent: agents, gross total, deductions, net pay.

### The registers

- **D4 — Livre de paie**: each agent's payslip, line by line, with the same wording, quantities, rates and amounts, then
  the totals. Agents are in the order of the payslips, by unit then by name. The employer's shares follow the net pay.
- **D5 — Journal de paie**: one row per agent, by unit with a subtotal: days, base salary, other gains, gross total,
  CNSS, IPR, other deductions, total of deductions, statutory benefits, net pay, shares of the ARPTC.
- **D6 — Summary**, in three tables:
  - by item: the agents, the amount of the month, the adjustments of past months, the total;
  - by service: the agents and the totals;
  - the items of each service.
- **D7 — A service** takes the agents of its bureaux. An agent posted above the services counts for their own unit. The
  posting is the one on the payslip.

### The returns

- **D8 — The body of an item** (« Organisme ») is a new choice of « Rubriques »: CNSS, DGI, INPP or ONEM, for a
  deduction or an employer's share only. The migration sets it on CNSS, CNSS-P and IPR. It can be corrected at any
  time, with its audit entry: it changes no pay, only where an amount is declared.
- **D9 — INPP and ONEM (asked)** are added as employer's shares, a rate of the base salary, without a rate. They cost
  the agent nothing. None is added when its code is taken.
- **D10 — A return lists the agents** with, for each: the base, the rate and amount of their share when the body has one,
  the rate and amount of the ARPTC's when it has one, the total. The CNSS adds the CNSS number; the DGI, the dependants.
- **D11 — Never a silent zero.** An employer's share open in the month without a rate: the amounts are « à renseigner »,
  the base is given, and a notice names the item.
- **D12 — Three parts**, each with its subtotal:
  1. the month;
  2. earlier months: an adjustment or a CNSS caught up, with the month concerned;
  3. affiliation pending, for the CNSS only: to declare once the number is known.
- **D13 — The amounts add up to the register**: what a month withheld and cost, whatever the month concerned. When a
  pending CNSS is caught up, the ARPTC's share is in the return of the original month, and a notice says so. So the
  bases have a subtotal per part, and no grand total.
- **D14 — The base of an adjustment** is the difference of base. When its rate changed too, the base is that of another
  contribution of the same adjustment, and the rate is left out.

### Page, files and access

- **D15 — One description, three outputs**: the screen, the PDF and the Excel file show the same tables.
- **D16 — The PDF** is A4 landscape, with the ARPTC logo, the month and the page number. **The Excel file** has one
  sheet per table and one row per line, with the agent and the unit in each row, so that filters and sums work. It has
  the final total, no subtotal.
- **D17 — Read by whoever reads « Calcul »**: Rémunération, its chef, the Direction RH. No new right.
- **D18 — The number of queries is fixed**, whatever the number of agents.

## Findings

Found while building, on 2026-12-17.

- **An optional choice that the server wants empty, not null**: « Organisme » could be set, then no longer removed, and
  a deduction without one was refused. The form now sends an empty text for it (`Champ.vide`).
- **The search of the page leaves out the totals** of what it filters; the files always hold the whole document.
- **Volume**, with 500 agents and six closed months: the livre in 0.4 s on the screen, 0.9 s in PDF and 0.5 s in Excel;
  the six others in 0.3 s at most.
- **Migration**: the 272 payslip lines and the 38 payslips of demo data made by `main` are unchanged; a second `migrate`
  changes nothing. The months they close have no rate for ARPTC's shares, so the returns say « à renseigner ».
- **`create_demo_agents` failed when run again after `create_demo_periodes`**, which corrects the hiring date of one
  agent. This was so before 6.17, and is fixed here.

## To confirm with the ARPTC

- **`Q65` — Registers and returns.** What do the current livre and journal de paie look like? Which forms do the four
  bodies ask for, on paper or as a file, how often, and in which currency and at which rate? What are the rates of the
  INPP and of the ONEM, and on which base: base salary or gross total? Which numbers identify the ARPTC?

## Risks

- **A return may not match the official form.** It gives figures to copy, and the guide says so.
- **The rates of the ARPTC's shares are missing.** A month closed without them keeps no amount: the return gives the base.
- **A bureau whose parent or name changed later** would show under its name of today in the summary. The structure never
  changes (organisation D8); only a name can be corrected.
