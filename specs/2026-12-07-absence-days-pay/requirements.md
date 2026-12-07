# Days of absence for pay — requirements

Roadmap phase **5.5 Days of absence for pay**: the days of absence that change each agent's pay,
counted by SyRH, completed by Administration du personnel and handed to Rémunération in a
validated monthly statement (`ADM-01`, `ADM-07`, `Q14`). Fifth phase of Milestone 5; it builds on
the absences (5.2) and the monthly list of sick and maternity leave (5.4).

Branch: `feature/absence-days-pay`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-01`: enter each agent's days of absence, for the salary; by Administration du personnel,
    with no time-clock interface;
  - `ADM-07`: send the month's unpaid absences to pay, after validation;
  - `REM-25`: base salary is days worked × daily rate, on a configurable monthly base (26 days on
    the current payslip).
- **Open question Q14**, answered on 26 November 2026: no interface with the time clock.
- **Already in place**:
  - `referentiels.TypeAbsence.effet_paie`: « Rémunérée », « Transport non versé », « Retenue sur
    salaire », « Non rémunérée »;
  - `agents.Absence`: one agent's absences never overlap; validated, shortened or cancelled;
  - the page « Maladie et maternité » and `GET /api/agents/absences/paie/` (5.4 D11 to D13, D20):
    live, calendar days, sick and maternity leave only;
  - `JourFerie`: the holidays, by date;
  - `validations.Operation`: the circuit (author, superior, optional Direction RH approval), today
    always about one agent.

## Scope

### In scope

1. The days of absence per agent, month and effect on pay.
2. The monthly statement: submission, validation, frozen figures, corrections.
3. The page « Absences pour la paie », which replaces « Maladie et maternité ».
4. The « Saisie du mois » grid.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Amounts, daily rates, the deductions themselves | Milestone 6 (`REM-25`, `REM-27`) |
| Reading the statements into a pay period | Phase 6.9 |
| Days before a hire, after an exit or during a suspension | Milestone 6, from the contract and the suspension |
| Paid absences (leave, missions, authorised absences) | Phase 5.7, monthly attendance report |
| Half days and hours | Not recorded; overtime is phase 5.6 |
| Validating several absences at once | Not planned; see « Findings » if the need shows |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-07.

### Counting the days **(asked)**

- **D1 — Nothing typed twice.** The days come from the validated absences, to their actual end,
  cancelled ones left out. There is no separate count to enter.
- **D2 — Only what changes pay.** « Transport non versé », « Retenue sur salaire » and « Non
  rémunérée ». Paid absences stay out.
- **D3 — Monday to Saturday.** Sundays and public holidays are not counted, to fit the 26-day
  base. Calendar days are shown next to the count. Annual leave keeps its own Monday to Friday
  count (5.3 D1).
- **D4 — A full month is 26.** A month has 23 to 27 countable days. An agent whose absences cover
  all of them counts 26; otherwise the days counted, never more than 25, so that a day worked is
  always a day paid.
- **D5 — Several effects in one month.** D4 applies to the agent's total. When it changes that
  total, the difference goes to the effect with the most days (on a tie, the one that weighs most
  on pay: non rémunérée, then retenue sur salaire, then transport non versé).
- **D6 — 26 is a general parameter**, `jours_base_paie`, dated like the others, 26 by default,
  bounds 20 to 31; « 25 » above is the base minus one. Milestone 6 reads the same parameter.

### The monthly statement **(asked)**

- **D7 — Submitted, then frozen.** Administration du personnel submits a month. Its figures are
  stored at that moment, and those are the figures the chef sees and validates. One line per
  agent, month concerned and effect: days, calendar days, the agent's unit at that month's end,
  and the absences behind it (type, first and last day in the month).
- **D8 — The existing circuit.** A new operation type « Relevé des absences », with no agent: every
  other type still requires one, by a database constraint. Its author never validates it; when
  the chef prepares it, it goes to the chef's own superior. « À valider » names the month and
  opens the page.
- **D9 — Rejection.** The reason shows on the page. Anyone who prepares statements can then submit
  the month again, with fresh figures. The rejected statement is kept as it was and can no longer
  be resubmitted itself.
- **D10 — Month order.** The first statement may be for the current month or any past one. Each
  next one is for the following month, once the previous is validated: no gap, no future month.
  The current month may be submitted before it ends; what changes after is a correction. An
  empty month is submitted too.
- **D11 — Months before the first statement** are shown live, and never corrected.
- **D12 — Corrections.** At each submission SyRH recounts every month already validated and
  compares it with what the statements have given for it, corrections included. Each difference
  becomes a line, plus or minus days, for the month concerned. A difference is therefore sent
  once only. Absences entered late, shortened or cancelled, and holidays changed afterwards, are
  all covered.
- **D13 — Pending absences warn, they do not block.** The page lists those of the month that
  change pay and await validation or are still drafts. They stay out, and come in the next
  statement once validated.

### The grid **(asked)**

- **D14 — « Saisie du mois ».** One row per agent of a service, one column per day. Choose a type,
  click the days, save. Absences already recorded show in their cells and cannot be clicked;
  neither can Sundays and holidays.
- **D15 — Types offered.** Ordinary types with no required piece and not taken from annual leave:
  « Absence autorisée » and « Absence injustifiée » as seeded. The others stay on the fiche, with
  their pieces and previews.
- **D16 — Consecutive days.** Clicked days with only Sundays or holidays between them become one
  absence. An unclicked Saturday separates two absences.
- **D17 — All or nothing.** The absences are saved and submitted together, by the rules of the
  fiche. One error saves nothing, and each refused row says why. A type without validation is
  recorded at once, as on the fiche.
- **D18 — A month already submitted** can still be completed; the grid says that the days will
  come as a correction.

### Screens and access

- **D19 — One page (asked).** « Absences pour la paie » replaces « Maladie et maternité », with one
  menu entry; the old address redirects. It shows the month, the service filter, one row per agent
  with the days per effect and the calendar days, the absences behind them, the corrections in
  their own section, the pending absences (D13) and the statement's status. A submitted or
  validated month shows its frozen figures, the others live ones.
- **D20 — The statement is for the whole ARPTC.** The service filter narrows what is shown, not
  what is submitted.
- **D21 — Who prepares and reads.** Administration du personnel and its chef submit (a new
  permission, `agents.soumettre_releve_absences`) and fill in the grid (their right to record
  absences). Administration du personnel, Rémunération, their chefs and the Direction RH read
  (`agents.view_absences_paie`, 5.4 D13). `403` for the others.
- **D22 — What the statement never holds.** No amounts, reasons (« Motif »), birth dates or pieces.

## To confirm with the ARPTC

- **Saturday counts (D3).** An absence entered Monday to Friday counts 5 days, and 6 when it
  runs to Saturday. Agents who do not work on Saturdays need a rule for when to include it.
- **A full month is 26 (D4)**, whatever the number of holidays.
- **The date in the month** when the statement must reach Rémunération; SyRH sets none.

## Findings

- **A month may hold several rejected statements.** Each submission is its own row; a rejected one
  is marked replaced when its month is submitted again, so nothing is overwritten.
- **A rejected first statement leaves the month open.** Until one is validated, any month up to
  the current one can be submitted, so a wrong first month is put right by a rejection. Once
  validated, the choice is final.
- **Changing the parameter or a holiday corrects past months.** The recount reads them as they are
  today, so a value changed for a month already validated gives corrections in the next statement.
- **A correction lists the absences as they are today**, not those of the original statement: a
  cancelled absence shows « Aucune ».
- **The validator may not open the page.** The circuit follows the hierarchy, not the profiles: a
  superior without `view_absences_paie` can validate the statement but sees only its month. At the
  ARPTC the superior is the Chef de service — Administration du personnel, who has the right.
- **Absences from the grid are validated one by one.** « À valider » has no group validation; worth
  adding if the grid is used for many agents each month.
- **The grid records no reason (« Motif »).** It is added on the fiche only while the absence is a
  draft or rejected.
