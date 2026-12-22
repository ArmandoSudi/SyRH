# Parallel run — requirements

Roadmap phase **6.18 Parallel run**: for at least two consecutive months, the official payroll goes on paying the agents
while SyRH computes the same months. SyRH compares the two, item by item; every difference is explained in writing
before the Direction RH approves the switch, from which SyRH pays.

Branch: `feature/parallel-run`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: section 12 (« une paie en double (ancien et nouveau système) pendant au moins deux mois avant
  la bascule ») and section 12.4 (« La paie calculée par le SIRH est comparée à la paie officielle pendant deux mois
  consécutifs ; tout écart est expliqué avant la bascule »).
- **Already in place**: the months of pay, closed by the circuit (6.3, 6.10); « Calcul », live until the submission, then
  saved; payslips with their lines (6.10); the control report, which compares SyRH with SyRH, month over month (6.12);
  transfer orders (6.13); adjustments of closed months (6.14); payslips by email (6.20); an Excel template read with its
  errors cell by cell, for the agents (2.x).
- **Missing**: SyRH knows nothing of what the official payroll paid. A closed month is taken as paid by SyRH: nothing
  stops its transfer order or its emails, and a later correction of it would be paid by SyRH.

## Scope

### In scope **(asked)**

1. **The parallel run**: its first month, its months, its end by an approved switch.
2. **The official figures of a month**, from an Excel template filled by Rémunération, item by item.
3. **The comparison**, per agent and per item, on screen, in PDF and in Excel.
4. **A written explanation of every difference**, for one agent or for several at once.
5. **No payslip email and no transfer order** for a month of the run.
6. **Demo data**, the user guide and the wrap-up.

### Out of scope

- Reading the official payroll software's own files, or any direct link with it.
- The twelve months of pay history to take over (`REP-03`).
- Correcting a difference from the comparison: the correction is made where the figure comes from (file, scale, item).
- Paying the agents what the official payroll owes them: typed in « Éléments du mois », if the ARPTC decides so.
- The pay of interns and day labourers.

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-22. The others are working rules, each in
one place in the code.

### The run

- **D1 — One run, from a chosen month**: Rémunération starts it on a month that is not closed, and every following month
  belongs to it until the switch. There is one run at most. Without one, SyRH works as today.
- **D2 — Started by mistake**, it is cancelled as long as none of its months is closed. Its imports and explanations go
  with it, and stay in the audit log.
- **D3 — A month of the run is worked as any other**: started, computed, controlled, closed by the circuit. The closing
  does not wait for the official figures, which may come later; its confirmation says when they are missing or when
  differences are not explained, because a closed month can no longer be corrected.
- **D4 — A month of the run is never paid by SyRH (asked)**: no transfer order, no payslip by email, each refused with
  the reason, by the API as well as on screen. This stays true after the switch.
- **D5 — Its documents say so**: the payslips are marked « DOUBLE PAIE — NE PAS REMETTRE / PARALLEL RUN — DO NOT ISSUE »,
  and « États et déclarations » warns that the official payroll makes the declarations of the month.

### The official figures

- **D6 — An Excel template per month (asked)**: one row per agent of the month in SyRH, with matricule and name, one
  column per pay item in force for the agent (gains, benefits, deductions; not the employer's shares), then « Autres
  gains », « Autres retenues » and « Net à payer ». « Autres » takes what the official payroll has and SyRH has no item
  for. It holds no figure of SyRH: the official ones are typed without seeing them.
- **D7 — An empty cell is zero.** Net à payer is required, and must be what the row's items give, to the cent: a typing
  error is not to be read as a difference. An amount is positive or, for an adjustment, negative, in USD.
- **D8 — All or nothing**: a file with an error is refused whole, with every error by cell: unknown matricule, the same
  one twice, an unreadable amount, a net that does not add up, a missing column, the wrong month. An agent SyRH does not
  pay that month, but known to SyRH, is accepted: it is a difference.
- **D9 — Imported again, a file replaces the former one**, until the switch is submitted. Who imported it, when, and how
  many agents and what net it holds are shown and audited. The figures are kept, not the file.

### The comparison

- **D10 — SyRH's side** is the live calculation until the closing is submitted, then the saved payslips: errors can be
  found and corrected before closing.
- **D11 — Item by item, then the net (asked)**: an item's amount is the sum of its lines on the payslip, adjustments and
  catch-ups included. « Autres gains » and « Autres retenues » have nothing opposite them in SyRH. Any difference
  counts, from one cent.
- **D12 — An agent on one side only** is one difference, « absent de la paie officielle » or « absent de SyRH », not one
  per item. An agent « À compléter » in SyRH is shown with what is missing.
- **D13 — The report** gives the agents compared, identical and different, the net of each side and their difference, the
  total per item, then each agent with a difference. It is filtered by unit, item and state (to explain, explained), and
  leaves in PDF and Excel with its explanations: it is the written record of the run.

### The explanations

- **D14 — Each difference gets a cause and a reason in writing (asked)**: « Erreur dans SyRH », « Erreur de la paie
  officielle », « Règle différente », « Arrondi » or « Autre », and a text. The net of an agent needs none: it follows
  from the items.
- **D15 — For several agents at once**: the same item, the same cause and text, for the agents chosen. A rule read
  differently touches everyone.
- **D16 — It holds for the two amounts it explains**: if either changes, by an import or a correction, the difference is
  to be explained again. It can be changed or removed until the switch is submitted.

### The switch

- **D17 — Two consecutive months, at least**: the switch can be submitted once the last two closed months of the run
  follow each other, both with their official figures and every difference explained. Otherwise the page says what is
  missing, month by month.
- **D18 — Through the circuit**: Rémunération submits, its chef validates, the Direction RH approves, as for a closing.
  Rejected, the run goes on. While it is in the circuit, imports and explanations are locked.
- **D19 — From the month after the last closed one**, SyRH pays: transfer orders and emails are open. The approval
  cannot be undone, and no other run can be started.

### After the switch

- **D20 — SyRH does not pay the adjustments of a month of the run**: it does not know what the official payroll paid,
  and the correction of an error of SyRH alone would pay the agent twice. « Calcul » and « État de contrôle » name the
  agent, the month and the amount SyRH finds; what is really due is typed in « Éléments du mois ». The same goes for a
  trop-perçu a month of the run left to the next one. During the run they are computed as usual, and compared.
- **D21 — What goes on**: the CNSS still pending is caught up, the loans continue from what SyRH withheld, and the school
  bonus of a month of the run counts as the year's. A loan the official payroll withheld differently shows as a
  difference: its balance is set right by « Remboursement anticipé » or a new entry before the switch.

### Access

- **D22 — Rémunération and its chef** start or cancel the run, import, explain and submit the switch; the Direction RH
  reads everything and approves. Nobody else sees anything: these are salaries.
- **D23 — In the audit log**: the start, the cancellation, each import, each explanation, the switch.
- **D24 — The number of queries is fixed**, whatever the number of agents; with 500 agents, an import takes under 10
  seconds and the comparison of a closed month reads in under 2.

## Findings

- **Volume** (500 agents, two closed months, a difference for each agent): the import takes 0.45 s on a closed month and
  3 s on the month in progress; the comparison of a closed month 0.15 s; the live one 2.3 s, against 2.1 s for « Calcul »;
  one explanation for 500 agents 2.4 s, each agent's being saved with its audit entry; the PDF 0.75 s, the Excel 0.4 s; the page, which compares every closed month, 0.33 s for two.
- **Migration** on `main`'s demo data, `create_demo_envois` included: the payslips and their lines are byte-for-byte the
  same, the transfer order and the sending are untouched, no run exists and a transfer stays open. A second `migrate`
  and a second run of the demo commands change nothing. `create_demo_double` refuses that database, whose months are paid.
- **Two closings in the circuit.** The next month's closing could have been submitted during the run and approved after
  the switch, on figures nobody had compared: the switch is refused while a closing waits, and when a month was
  closed since its submission.
- **Walkthrough**: every part of validation 7. It showed links too pale to read on white, a tab opened from
  « Validations » out of sight in the bar, tall squeezed rows on a phone, and « Calcul » saying of a late change both that
  it was paid and that it was not: all corrected.
- **The payslip's mark** runs across the page: a text search in the PDF finds its letters apart, not the words.
- **Tests**: 2,328 backend tests (49 for this phase), 656 frontend tests.

## To confirm with the ARPTC

- **`Q67` — Parallel run.** Which two months, and who pays them? Can the official payroll give its figures item by item, in
  Excel? From what difference must an explanation be written? What is done for an agent the official payroll paid
  wrongly? Who signs the switch?

## Risks

- **The official figures are typed or pasted by hand**: the net that must add up (D7) catches most errors, not two that
  cancel out.
- **A rule of SyRH still waiting for an answer** (`Q48` to `Q66`) shows as the same difference for everyone. D15 keeps it
  bearable; the answer may ask for a correction of SyRH.
- **A late decision about a month of the run is not paid by itself** (D20): Rémunération must read the notice.
- **An error of SyRH found after the closing** stays in the saved month; its explanation says so.
