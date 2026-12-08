# Monthly attendance report — requirements

Roadmap phase **5.7 Monthly attendance report**: each month, the days every agent was expected,
present and absent, by agent and by service, with the absenteeism rate (`ADM-08`). Seventh phase of
Milestone 5; it reads the absences (5.2) and the public holidays (5.3).

Branch: `feature/attendance-report`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**, `ADM-08`: produce the monthly attendance statement by agent and by
  service, and the absenteeism rate.
- **No time clock** (`Q14`): an agent in service is present unless an absence says otherwise.
- **Already in place**:
  - `Absence` with its actual end, its cancellation and its type; `JourFerie`;
  - contracts, suspensions, exits and dated assignments;
  - the « Présences » menu entry (`access_personnel`), an empty page so far;
  - the `.xlsx` export of the retirement forecast and the print styles of the fiche.

## Scope

### In scope

1. Which absence types count in the absenteeism rate.
2. The count of expected, present and absent days, by agent and by service.
3. The « Présences » page, its Excel file and its printout.

### Out of scope

| Item | Where it goes |
| --- | --- |
| A grid with one column per day | Not planned: totals by type were chosen |
| Validation or freezing of the report | Not planned: the pay figures are frozen in « Relevé pour la paie » |
| Trends over several months, dashboard figures | 9.3 |
| PDF produced by the server | 9.2; the browser saves the printout as PDF |
| Lateness, hours of presence | Not planned without a time clock |
| Overtime in the report | « Heures supplémentaires » and « Relevé pour la paie » (5.6) |
| Interns and day labourers | 5.8, 5.9 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-08.

### The count

- **D1 — Expected days (asked).** Monday to Friday, without public holidays, as for annual leave.
  « Relevé pour la paie » counts Monday to Saturday, so the two differ; the page says so.
- **D2 — In service.** A day is expected of an agent only under a validated contract, before a
  validated exit and outside a validated suspension, until the actual return.
- **D3 — Absent days** are the expected days covered by a validated absence that is not cancelled,
  to its actual end, whatever its effect on pay. Absences recorded without validation count too.
- **D4 — Present days** are the expected days without an absence. A mission has its own column: its
  days are neither present nor in the rate at first (D6).
- **D5 — The current month** is counted up to today, included. A future month is refused.
- **D6 — The absenteeism rate (asked)** is the absent days of the types that count, divided by the
  expected days, as a percentage with one decimal; a dash without expected days. A setting on each
  type, « Compte dans l'absentéisme », says whether it counts. At the migration, types of nature
  « maladie » and the seeded absence autorisée and absence injustifiée count; every other type does
  not. A new type does not unless ticked.
- **D7 — The setting stays editable** once absences use the type, unlike its other rules: it changes
  no absence and no pay. A change applies to every month, past ones included.
- **D8 — Always live (asked).** Nothing is stored. An absence entered, shortened or cancelled late
  changes a past month. The number of absences of the month awaiting validation is shown, since
  they are not counted.

### Services

- **D9 — Each day goes to the unit of that day**, by the agent's validated assignment; an interim
  changes nothing. A transfer during the month splits the agent's days between the two units.
- **D10 — A unit's figures include the units below it.** Days without an assignment are under « Sans
  service », so the total is always that of the ARPTC.
- **D11 — One row per agent**, with the days spent in the chosen service; without a service, all
  their days. The unit shown is the last one of the month within that choice.

### Screens **(asked)**

- **D12 — The « Présences » page** replaces the empty one. A month, a service, and two views: « Par
  agent » and « Par service ». Above them, the expected days, the present days and the rate of
  the choice.
- **D13 — Columns (asked)**: expected, present, absent by type, and the rate. Only the types with
  days that month have a column. The types that count in the rate are marked.
- **D14 — Excel (asked).** One file, two sheets, « Par agent » and « Par service », with the month and
  service shown on the page.
- **D15 — Print (asked).** A4 landscape, light theme, the view on screen with every row, the month,
  the service, the print date and the user's name.

### Access

- **D16.** Whoever opens « Présences » reads the report and its Excel file: Administration du
  personnel and its chef, the Direction RH and the Auditeur. The setting is changed by the
  reference editors. The report shows no reason and no document.

## To confirm with the ARPTC

- **Which absences make the rate**: the starting list of D6 is an assumption.
- **Agents who work on Saturdays**: their Saturdays are not in this report (D1).
- **Missions**: whether their days should be shown as present (D4).
- **Chefs of other services**: whether they should receive their own service's report; they have no
  access today.

## Findings

- **A replaced type has two columns.** Columns follow the type's row, so a type closed and reopened
  during a month appears twice, each with its own setting.
- **A suspension past its planned end** keeps the agent out of the report until a validated return
  (D2), as it does for their status.
- **The count of pending absences** for a service reads the agent's unit on the last day counted, as
  « Relevé pour la paie » does, not day by day as D9.
- **The landscape sheet is set while the page is open.** A named CSS page printed a blank portrait
  sheet at the end.
- **No demo data was added**: the demo absences already fill the report.
