# Variable items intake — requirements

Roadmap phase **6.9 Variable items intake**: the month's pay takes its absences and overtime from the
validated monthly statement, and pays the interims and withholds the deductions decided by a sanction.
They join the calculation of [6.4](../2026-12-15-base-salary/requirements.md) to
[6.8](../2026-12-15-deductions/requirements.md).

Branch: `feature/variable-items`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-02`: the month of pay takes in the validated variable items automatically.
  - `CAR-09`: the interim bonus is paid for the exact period of the interim.
  - `ADM-10`, `REM-23`: overtime is paid by band, with dated rates.
  - `CAR-11`: a sanction may carry a deduction from the salary.
  - Section 7.6: overtime and interims are gains, with their hours or days, rate and amount.
- **Fixed rules** (`missions.md`): a month of pay is 26 days; CNSS, IPR and union dues apply to the base
  salary only; pay is in USD only.
- **Questions**: `Q11` (answered): the interim bonus depends on the grade. `Q46` (open): the pay of a
  mise à pied.
- **Already in place**:
  - the monthly statement, validated and frozen: days of absence by effect with their dates, minutes of
    overtime by band, and the corrections of earlier months (5.5, 5.6);
  - the dated overtime rates (« Heures supplémentaires » in Référentiels), which nothing reads yet;
  - the validated interims (3.3) and sanctions, with `retenue_au()` (3.8);
  - the pay items « Prime d'intérim » and « Heures supplémentaires », found by role (6.1), and the
    interim scale, an amount per grade (6.2);
  - promotions dated in the month: the month is already cut where the grade changes (6.4 D4).
- **Missing**: an hourly rate, and a pay item for the deduction decided by a sanction.

## Scope

### In scope **(asked)**

1. **The monthly statement as the source** of absences and overtime, and the closing that waits for it.
2. **Overtime**, with its hourly rate.
3. **Interim bonuses and the deductions decided by a sanction**.
4. **The API and « Paie › Calcul »**.
5. **Demo data**, the user guide and the wrap-up.

Promotions need no new code: the worked cases check them with each new item.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Paying the corrections of earlier months, and a promotion entered late **(asked)** | Phase 6.14 |
| Items typed by Rémunération each month, « Quantité × taux », « Taux × base » gains and benefits, items per grade added by Rémunération **(asked)** | A new phase, 6.21 |
| Bonuses of a distinction, recorded in Congolese francs **(asked)** | Phase 6.21, after `Q55` |
| Storing the results | Phase 6.10 |
| Salary advances | Phase 6.15 |
| Cost of overtime per service | Phase 6.17 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-15. The others are
working rules, each in one place in the code.

### The monthly statement

- **D1 — The validated statement is the source (asked).** Once the month's statement is validated, the
  pay reads its frozen lines. An absence or overtime entered, cancelled or changed afterwards no longer
  moves the month: it comes as a correction in the next statement.
- **D2 — Before that, « provisoire » (asked).** Without a validated statement, the calculation reads the
  validated absences and overtime as they are today, and the page says the figures are provisional. A
  statement awaiting validation or rejected changes nothing.
- **D3 — The days.** The frozen line gives the days of an agent in service all month. For an agent in
  service part of the month, the days are counted from the line's dates, within the agent's own days
  (6.4 D5).
- **D4 — No closing without it (asked).** The closing of a month is refused at submission, validation and
  approval while its statement is not validated. Starting the month, and the school bonus, do not wait.
- **D5 — Months before the first statement.** Such a month can no longer have a statement (5.5 D10,
  D11). Its figures stay live, the page says so, and its closing does not wait.
- **D6 — Corrections of earlier months are shown, not paid (asked).** The page says how many agents have
  some in the month's validated statement; the detail lists them: month, days or hours, plus or minus.
- **D7 — Nothing lost in silence.** Overtime of an agent who has no counted day in service in the month,
  such as a last night of work that ends in the next month, cannot be paid there: the page names these
  agents and their hours.

### Overtime

- **D8 — The hourly rate (asked)** is the monthly base salary / 26 / 8. 26 is `jours_base_paie`; 8 is a
  new general parameter, « Heures de travail d'un jour de paie » (`heures_jour_paie`), in hours, from 4 to
  12, 8 since 1 January 2015.
- **D9 — The amount of a band** is the hourly rate × the hours × (100 % + the band's rate). Minutes count
  exactly. One line per band, rounded once to the cent, half up.
- **D10 — One rate per month.** The statement gives no dates, only a total per band: the base salary is
  that of the first counted day in service, and the parameters and the bands' rates are those of the 1st
  of the month. A promotion raises the hourly rate from the next month.

### Interims

- **D11 — The interim holder's own grade (asked).** The amount is the one of the grade held on each day.
  The grade and the pay of the replaced holder do not count, and the interim changes nothing else in the
  holder's pay.
- **D12 — The days.** The counted days in service covered by a validated interim. All of them: the
  agent's days due, so a full month gives exactly the amount of the scale. Otherwise the days counted, at
  most the days due minus one, and at least one. Several interims in a month count together.
- **D13 — Read directly** from the validated interims, since the statement does not hold them.
- **D14 — Split by amount.** Each day of interim takes the scale's amount for the grade held that day. The
  days with the same amount form one line, apart from the salary's periods: a change of the interim scale
  does not cut them. The difference in days goes to the line with the most days of interim. Absences do
  not reduce the bonus, as for the seniority bonus.

### Deductions decided by a sanction

- **D15 — The amount** is the sanction's rate × the base salary of the days it covers, from its date of
  effect for its number of months. Only validated sanctions count.
- **D16 — The days.** The counted days in service that are covered and not already lost to an unjustified
  absence, counted in each salary period, at most its days due minus its days of absence. A sanction that
  covers the whole period takes exactly those. A deduction that
  starts on the 16th for one month is thus shared between two months.
- **D17 — One line per sanction**, rounded once. Several add up. Together they never exceed the base salary
  really paid less CNSS, IPR and the « Taux × base » deductions, the latest reduced first: the net pay
  never falls below zero.
- **D18 — After the contributions.** The deduction does not reduce the base of CNSS, IPR and union dues.
- **D19 — Its own item.** A new role « Retenue sur décision », and an item `DEC` (« Retenue sur décision »,
  « Deduction by decision », nature « Retenue », order 35), created by a data migration unless the code or
  the role is taken.
- **D20 — The sanction stays confidential.** Rémunération does not read sanctions (3.8 D14). The
  calculation shows « Retenue sur décision », the dates, the rate and the amount; never the type, the
  reason or the decision's reference.
- **D21 — A mise à pied** has no other effect on pay than its rate, until `Q46` is answered.

### Totals and gaps

- **D22 — The totals.** Overtime and interims enter the gross total, so also the base of the items on
  « Total brut ». They are not in the base of CNSS, IPR and union dues. The deduction by decision enters
  the total of deductions.
- **D23 — Never a silent zero.** A missing item, interim amount, band rate or hours parameter makes « À
  compléter », with the reason, the agents it concerns and no other: an agent without overtime needs no
  band rate.

### The page and access

- **D24 — « Paie › Calcul ».** A message says whether the figures come from the validated statement, are
  provisional, or precede the first statement. A column « Variables » shows overtime + interim, with each
  below it; « Retenues » tells the part by decision. The totals add the three.
- **D25 — The detail** gives the hourly rate, then the hours, rate and amount of each band; the days,
  the dates and the amount of the interim; each deduction by decision; the corrections.
- **D26 — « Paie › Périodes »** says why the closing cannot be submitted, with a link to « Relevé pour la
  paie ».
- **D27 — Who.** Reading follows 6.4 D14. No new right, nothing stored, and the number of queries stays
  fixed.

## To confirm with the ARPTC

- **`Q52`**, new: how many hours make a day of pay? Is the hourly rate taken on the base salary alone? Are
  directors and other cadres paid overtime?
- **`Q53`**, new: is the interim bonus that of the interim holder's grade or of the post held? Is it
  reduced by absences, and is there a minimum duration?
- **`Q54`**, new: does a deduction by decision apply to the base salary alone, before or after the
  contributions, and is there a legal maximum?
- **`Q55`**, new: is the bonus of a distinction paid with the salary, and at which exchange rate?
- **`Q46`**, still open.

## Risks

- **The worked cases prove the rules above, not those of the ARPTC.** `Q52` to `Q54` can change the
  amounts; each answer is one rule to change.
- **Corrections wait for 6.14.** Until then a late absence or late overtime is seen and not paid. 6.14 must
  come before the first real payroll.
- **A closing already awaiting validation** when this phase is installed is refused until its statement is
  validated (D4). No real month is closed in SyRH yet.

## Findings

Noted while building, 2026-12-15:

- **Setting the school bonus** had to stop following `blocage_cloture`, which now also waits for the
  statement: the API adds `releve_manquant` so the page can tell the two apart (D4).
- **An overtime night across two months** is split by the statement, so an agent who left on the 30th can have
  minutes in a month with no day in service: this is the case of D7, checked by a test.
- **The demo overtime** cannot be dated in the future: run before the first Thursday of the month is over,
  `create_demo_calcul` leaves it out and adds it the next time.
- **At 1280 pixels** the twelfth column pushed « Voir » out of sight: « Prime d'ancienneté » became
  « Ancienneté » in the table's header, and the cells are tighter.
- **The screenshots** 137 and 130 need the month's statement before and after its validation: the capture script
  takes the one that the database allows.
