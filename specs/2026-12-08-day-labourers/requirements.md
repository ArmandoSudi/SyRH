# Day labourers — requirements

Roadmap phase **5.9 Day labourers**: a register of day labourers separate from the agents', the days
they worked, the monthly statement for pay, and hiring one without typing their identity again
(`ADM-21`, and for day labourers `ADM-22`, `ADM-23`). Last phase of Milestone 5.

Branch: `feature/day-labourers`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-21`: identity, service, task, daily rate, days worked;
  - `ADM-22`: send pay the month's statement of days worked;
  - `ADM-23`: registers separate from the agents', with a way to become an agent without retyping.
- **Size** (`Q15`): about 20 day labourers. **Currency**: pay is in USD only (`REM-11`).
- **Already in place**: the interns' register of 5.8 (person, engagement, change of last day,
  documents, hiring), the statement of 5.5 and 5.6 with its corrections, the « Saisie du mois » grid.

## Scope

### In scope

1. Day labourers, their engagements, extension, early end, cancellation and documents.
2. The monthly grid of days worked and the statement sent to pay.
3. Hiring from the register.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Paying them, contributions and tax, their bank accounts | Milestone 6 |
| Half days, hours, overtime of day labourers | Not planned; to confirm below |
| An alert before an engagement ends | Not asked in `ADM-21` to `ADM-23` |
| Printed agreements | 9.1 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-08.

### The register

- **D1 — A day labourer and their engagements.** A person, with the same identity and contact fields
  as an intern. They may have several engagements, one at a time. They have no matricule and are
  never in the agents' lists, counts or statements.
- **D2 — An engagement**: service, task (typed, with the ones already used suggested), first and last
  day, and the **daily rate in USD (asked)**, required, with two decimals. A new rate is a new
  engagement, so days already worked keep theirs.
- **D3 — No second file for the same person.** At entry, day labourers with the same name and date of
  birth are shown first.
- **D4 — An engagement is validated (asked)** by the author's superior: operation type « Engagement
  d'un journalier ». A draft or rejected one is corrected; a validated one is not. The identity is
  then corrected by the chef or the Direction RH only; the phone and email stay open.
- **D5 — Extension and early end** are a new last day with a reason, validated the same way:
  « Prolongation ou fin d'engagement ». One may be pending at a time. The new last day cannot come
  before a day already worked.
- **D6 — Cancellation**, with a reason, for a validated engagement without any day worked. Nothing is
  deleted.
- **D7 — Status**, computed, as for an internship.
- **D8 — Documents (asked)** are optional, encrypted, and withdrawn with a reason, as for interns.

### Days worked

- **D9 — A monthly grid (asked).** « Jours prestés »: one row per day labourer, one column per day, a
  box to tick. A day is open only within a validated engagement and up to today. Sundays and holidays
  are marked but can be ticked. The row shows its days and amount; the whole grid is saved at once.
- **D10 — A whole day, once.** A day counts as one day at the rate of the engagement in force.
  Unticking a day keeps its trace in the audit log.

### The statement for pay **(asked)**

- **D11 — Submitted, then frozen.** Administration du personnel submits a month. Each line keeps the
  person, service, task, days, rate and amount (days × rate). Operation type « Relevé des
  journaliers », validated by the author's superior, for the whole ARPTC.
- **D12 — Month order and rejection** follow the « Relevé pour la paie »: the first statement may be
  for any month already started, then each month in turn, one pending at a time; a rejected one is
  kept and the month submitted again. A month without days is submitted too.
- **D13 — Late corrections.** A day ticked or unticked after a month was sent goes into the next
  statement, as a difference, at the rate of its engagement. The grid says so.
- **D14 — A separate statement.** It is not merged with the agents' « Relevé pour la paie », whose
  lines are about agents. It has an Excel file with the same figures.

### Hiring

- **D15 — « Engager »** works as for an intern: identity and contact details filled in, both files
  linked in one transaction, once only, and not while an engagement or a change is pending.
- **D16 — The contract starts after the last day worked.** From its first day, no day can be ticked
  any more, and no new engagement is entered. Earlier days can still be corrected.

### Pages and access

- **D17 — « Journaliers » in the menu (asked)**, after « Stagiaires »: the engagements, filtered by
  name, task, service and status, with a link to « Jours prestés »; a page per day labourer.
- **D18.** Administration du personnel and its chef enter everything and submit the statement.
  Whoever opens Agents reads the register. Rates, amounts and « Jours prestés » are read by
  Administration du personnel, Rémunération, their chefs and the Direction RH; documents, phone and
  email by Administration du personnel, its chef and the Direction RH. « Engager » needs the right to
  hire. The audit log hides the same fields.

## To confirm with the ARPTC

- **The labour code** limits work by the day: past a number of days within two months (22, as we
  understand article 40), a new engagement may count as a permanent contract. Should SyRH warn, and
  from how many days? Their legal service should confirm the rule.
- **Sundays and holidays**: paid at the normal rate here.
- **Half days**: not recorded here.
- **The daily rate**: whether the Direction RH must approve it.

## Findings

- **One code for both registers.** The interns' register and this one share `apps/registres` and
  `features/registres`: identity, periods, changes of last day, documents and hiring. The interns' tests
  pass unchanged.
- **An early end awaiting validation already closes the days after it**, so its validation never meets a
  day worked since.
- **Corrections are net, per engagement and month**: one day ticked and another unticked cancel out.
- **Days of the months before the first statement are never sent.**
- **A month can be submitted before it ends**, as for the « Relevé pour la paie ». The days ticked after
  that come in the next statement as corrections.
- **Hiring ends the engagement**: it shows « Terminé » from the first day of the contract.
- **An engagement can be cancelled once all its days are unticked.** If those days had been sent to pay,
  the correction still goes.
- **The grid shows the days and the amount next to the name**, so that they stay in view at laptop width.
  At phone width only the statement below gives them.
