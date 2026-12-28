# Roadmap

High-level implementation order, in very small phases. Each phase is a slice that can be built,
tested and committed on its own, usually backend model + API + tests, then a screen.

Order follows the data flow: foundations, then the agent record, then Carrière, Administration
du personnel, Rémunération, Social, Formation. Each module feeds the next.

Requirement IDs refer to [`docs/cahier-des-charges-sirh-arptc.md`](../docs/cahier-des-charges-sirh-arptc.md).
`Qn` refers to [`docs/questions-ouvertes.md`](../docs/questions-ouvertes.md): a phase marked with
a question needs that answer, or builds the rule as a parameter.

Tick a phase when it is merged.

## Milestone 0 — Foundations

- [x] **0.1 Scaffold** — Django + DRF, Vue + Vite, PostgreSQL, health check, initial commit.
- [x] **0.2 Login** — session login, logout and "current user" endpoints with CSRF; login page;
  route guard that redirects anonymous users.
- [x] **0.3 App shell and design system** — PrimeVue with the French locale; light and dark
  themes; layout with side menu and top bar; demo dashboard and design guide page
  (see [`design.md`](design.md)).
- [x] **0.4 Roles** — one group per profile of section 3 of the spec; permissions exposed to the
  frontend; menu filtered by role.
- [x] **0.5 Base models** — abstract base with created/updated timestamps and author, shared by
  all business models.
- [x] **0.6 Audit log** — record author, time, old and new value on every write; read-only screen
  for auditors (`TRA-10`).

## Milestone 1 — Reference data

Small tables first, each with model, constraints, admin, API and tests.

- [x] **1.1 Organisation** — sites, directions, départements, services, bureaux, as a tree.
- [x] **1.2 Classification** — catégories, grades, échelons.
- [x] **1.3 Fonctions** — job functions.
- [x] **1.4 Contract types** — CDI, CDD, stage, journalier.
- [x] **1.5 Document types** — the supporting documents each event requires.
- [x] **1.6 Exit and suspension reasons** — with a "counts toward seniority" flag (`Q2`, `Q3`).
- [x] **1.7 Banks** — name, code (`REM-28`).
- [x] **1.8 General parameters** — dated key/value settings: child age limit (25), maximum
  children, retirement age (65), career length (30).
- [x] **1.9 Reference data screens** — one generic list/edit screen for administrators: the six
  flat lists (fonctions, contract types, banks, exit reasons, suspension types, parameters).
- [x] **1.10 Tree reference data screens** — the same editing for sites, organisation units,
  the classification, document types and required documents.

## Milestone 2 — Agent record (MVP)

The MVP goal: one reliable, historised agent record.

- [x] **2.1 Agent identity** — model with unique matricule, never reused (`SOC-01`, `Q5`).
- [x] **2.2 Contact details** — address, phone, email, emergency contact.
- [x] **2.3 Contract** — type, hiring date, probation, end date.
- [x] **2.4 Position history** — dated rows for service, function, grade, échelon, with no
  overlap (`SOC-02`, `SOC-03`).
- [x] **2.5 Bank account** — bank and account number per agent.
- [x] **2.6 Document storage** — upload, store and serve scanned documents behind authentication
  (`TRA-03`).
- [x] **2.7 Documents on events** — attach a document to an event; block validation without it
  (`SOC-04`).
- [x] **2.8 Agent list** — search by matricule, name, service, grade, function, status (`SOC-06`).
- [x] **2.9 Agent creation form** — hiring entry by Gestion de carrière (`CAR-01`, `CAR-02`).
- [x] **2.10 Agent summary page** — identity, current position, computed age and seniority,
  full timeline (`SOC-05`, `SOC-07`).
- [x] **2.11 Validation workflow** — draft, submitted, validated, rejected with reason; the
  author cannot validate: their superior does, by function (chef de bureau, chef de service,
  directeur), and approval by HR management is configurable per type of operation (`TRA-01`,
  `TRA-02`, `Q20`, `Q23`). Builds the MVP assumptions of `Q21`, `Q22` and `Q24` to `Q26`.
- [x] **2.12 Wife** — recorded on a marriage certificate; refused for a female agent's husband
  (`ADM-12`).
- [x] **2.13 Children** — recorded on a birth certificate, with no maximum number
  (`ADM-13`, `ADM-17`, `Q34`).
- [x] **2.14 End of dependant status** — death, divorce, a child's marriage, a child reaching
  25 completed years, with no extension (`ADM-15`, `ADM-16`, `Q1`).
- [x] **2.15 Data import** — load existing agents and dependants from a spreadsheet
  (`REP-02`).

**MVP checkpoint**: Gestion de carrière and Administration du personnel keep every agent's file
in SyRH.

## Milestone 3 — Gestion de carrière

- [x] **3.1 Promotions** — old and new grade, effective date, decision reference (`CAR-06`).
- [x] **3.2 Transfers and function changes** (`CAR-08`).
- [x] **3.3 Interim assignments** — post, replaced holder, dates (`CAR-09`).
- [x] **3.4 Suspensions** — mise en disponibilité (2 years, one renewal) and détachement, with
  return to service; no pay or benefits, dependants included (`CAR-08`, `Q4`).
- [x] **3.5 Seniority** — computed from hiring date, suspended during mise en disponibilité
  (`SOC-07`, `CAR-10`, `Q3`).
- [x] **3.6 Exit** — reason (retirement, death, licenciement, révocation, inaptitude; resignation
  to confirm, `Q2`), effective date, document; agent deactivated everywhere, never deleted
  (`CAR-16`, `CAR-19`).
- [x] **3.7 Retirement forecast** — agents reaching 30 years or 65 years, by year (`CAR-14`,
  `CAR-15`).
- [x] **3.8 Sanctions and distinctions** — dated types with their pay rule (deduction, period,
  amount), records on a decision under the workflow, sanctions read by Carrière, Direction RH
  and the Auditeur only (`CAR-11`).
- [x] **3.9 New exit reasons** — licenciement, end of a CDD, end of a contract during probation,
  end of internship, end of consultancy, next to retirement, death, révocation and inaptitude;
  each reason says whether it applies to agents, interns or consultants (Rémunération,
  2026-12-14).

## Milestone 4 — Alerts

- [x] **4.1 Alert engine** — scheduled job that computes upcoming deadlines.
- [x] **4.2 Career alerts** — end of probation, end of contract, retirement at 12/6/3 months,
  end of suspension, end of interim.
- [x] **4.3 Dependant alerts** — child approaching 25. Delivered with the alert engine (4.1): the
  `ENFANT_LIMITE_AGE` type, 90 and 30 days ahead; no other dependant deadline in the cahier des
  charges.
- [x] **4.4 Notifications** — in-app list, then email (`TRA-04`). The bell with the unseen count
  and the latest alerts, « vue » per user, the dashboard card « Mes alertes », and a daily email
  digest after the morning run, with an opt-out in « Mes préférences ».

## Milestone 5 — Administration du personnel

- [x] **5.1 Absence types** — reference data, with their effect on pay.
- [x] **5.2 Absences** — entry with supporting document and validation (`ADM-02`, `ADM-03`).
  Recorded on the agent's fiche with its piece, through the circuit unless the type is « Sans
  validation »; early return and cancellation once validated; the « Absences » page for every
  agent reader. « Maladie » becomes « Retenue sur salaire ».
- [x] **5.3 Annual leave** — entitlement, taken, balance (`ADM-04`).
- [x] **5.4 Maternity and sickness** — maternity leave (3 months, transport withheld) and sick
  leave (1 day to 6 months, salary deduction) flagged for pay (`ADM-05`, `ADM-06`, `Q8`). SyRH
  sets the last day of a maternity leave; sick leave adds up over 12 months and goes on to the
  Direction RH past six; the « Maladie et maternité » page for pay; three alerts.
- [x] **5.5 Days of absence for pay** — entered by Administration du personnel; no time-clock
  interface (`ADM-01`, `ADM-07`, `Q14`). Days counted Monday to Saturday from the validated
  absences, 26 for a full month; a monthly statement, validated and frozen, with later changes
  corrected in the next one; the « Saisie du mois » grid.
- [x] **5.6 Overtime** — entry with prior authorisation, classified by rate band (`ADM-09`,
  `ADM-10`). Four bands with dated rates, several agents at once, the Direction RH beyond a
  monthly ceiling (`Q21`, empty at first), and the hours in the monthly statement for pay.
- [x] **5.7 Monthly attendance report** (`ADM-08`). Expected, present and absent days by agent and
  by service, Monday to Friday, always live; the absence types that count in the absenteeism rate
  are set in Référentiels; Excel and print.
- [x] **5.8 Interns** (`ADM-19`, `ADM-20`, `ADM-22`, `ADM-23`). A register apart from the agents',
  validated by the superior; alert 30 and 7 days before the end; numbered A4 certificate; the
  month's allowances with Excel; hiring from the register without retyping.
- [x] **5.9 Day labourers** (`ADM-21`, `ADM-22`, `ADM-23`). A register apart from the agents', each
  engagement with its task and daily rate, validated by the superior; a monthly grid of days worked;
  a frozen statement for pay with late corrections and Excel; hiring without retyping.

## Milestone 6 — Rémunération

- [x] **6.1 Pay items** — configurable gains, deductions, contributions (`REM-01`, `Q10`).
  Dated items with French and English labels, a nature, a fixed calculation mode with its base
  or role, taxable and contributable flags and an order; the ARPTC's sixteen items created by a
  data migration; « Paie › Rubriques », edited by Rémunération.
- [x] **6.2 Pay scales** — dated amounts per grade, for every salary component (`REM-23`,
  `REM-24`, `Q7`, `Q11`). Versions per pay item from an effective date: amounts per grade,
  rates, IPR brackets, family allowance amounts; the fixed rules by migration; « Paie ›
  Barèmes », entered by Rémunération; `valeur_au()` for the pay engine.
- [x] **6.3 Pay period** — open, in progress, closed; closed periods are immutable (`REM-10`).
  One period per month, in order; closing through the validation circuit (Rémunération, its chef,
  the Direction RH); « Paie › Périodes »; `verifier_modifiable()` locks a submitted or closed
  month for the next phases.
- [x] **6.4 Base salary and prestation** — the prestation is base salary + transport over 26
  days; each day of unjustified absence deducts (base salary + transport) / 26 (`REM-25`). Days out
  of service removed and changes of grade split by days; « Paie › Calcul », computed live, stored
  from 6.10.
- [x] **6.5 Seniority bonus** — the same as the annual bonus, scale per grade (`REM-26`,
  `CAR-10`, `Q6`). Paid every month: the grade's amount per year × the completed years on the 1st,
  by days due, not reduced by absences; « Calcul » shows it with the gross total so far.
- [x] **6.6 Housing and transport** — transport counts as an expense incurred by the agent; it
  is withheld during sickness and maternity (`REM-27`). 1/26 per counted day, for sickness until
  `Q8` is answered; housing per grade, by days due, whole whatever the absences (`Q48`).
- [x] **6.7 Family allowances and school bonus** — from validated dependants: 20 USD per child
  and 30 USD for the wife, as parameters; the school bonus once a year, usually in September or
  October, for each child, at most 6 per agent, a flat amount by grade that HR sets (`ADM-17`,
  `REM-32`, `Q34`, `Q40`). Dependants counted on the 1st; allowances by days due; the bonus in full,
  in the month marked in « Périodes » (`Q49`).
- [x] **6.8 Deductions** — CNSS, 5 % of the base salary for the agent and the employer share on
  top (employee share zero while affiliation is pending, then regularised); IPR on the base
  salary only, at the rate of the bracket it falls in, brackets and rates set by HR; union dues,
  2 % of the base salary (`REM-03`, `Q9`, `Q41`). On the base salary really paid (`Q45`), at the
  values in force on the 1st; CNSS number entered by Rémunération; « Calcul » shows the net pay.
  The catch-up is in 6.10 (`Q50`, `Q51`).
- [x] **6.9 Variable items intake** — pull validated absences, overtime, interims and promotions
  into the period (`REM-02`). Absences and overtime come from the month's validated statement, which
  the closing waits for; overtime at base salary / 26 / 8 (`Q52`), interims on the holder's grade
  (`Q53`), and deductions decided by a sanction (`Q54`); corrections shown, paid from 6.14.
- [x] **6.21 Typed items and bonuses** — every item added in « Rubriques » is paid or withheld
  (`REM-01`, `REM-07`, `REM-24`): amounts and quantities typed in « Paie › Éléments du mois », locked and
  validated with the month; « Taux × base » gains and benefits; items per grade, by days due (`Q57`).
  The CNSS and the IPR stay on the base salary (`Q56`). Deductions above the pay are told, not cut.
- [x] **6.10 Payroll run** — compute every agent for a period; simulation before closing
  (`REM-09`); catch-up of the CNSS not withheld while the affiliation was pending (`Q51`). The
  submission saves the figures, a payslip per agent with its lines, and the circuit approves them; it
  is refused while an agent is « À compléter ». The catch-up comes in one go, never below zero.
- [x] **6.11 Payslip PDF** — bilingual, per the model in section 7.6 (`REM-29` to `REM-31`). One A4 page
  from the saved figures, for an agent or the whole staff, marked provisional until the month is closed;
  the ARPTC's logo, and its address in « Paie › En-tête du bulletin » (`Q58`, `Q59`).
- [x] **6.12 Control report** — month-over-month variance per agent, each linked to its cause;
  unexplained variances block closing (`REM-12` to `REM-17`). A file changed after the last paid month
  with no validated event is an anomaly: corrected, or justified in writing. The report is saved with the
  closing, for those who approve it; PDF and Excel (`Q60`).
- [x] **6.13 Bank transfer file** — one Excel file per bank: name, account number, amount
  (`REM-20`, `Q16`). Accounts go through the circuit, and only a validated one is paid (`REM-28`). A closed
  month has a first transfer order, then additional ones for the agents left out; nobody is paid twice, and a
  transfer sent back by the bank can be marked (`Q61`).
- [x] **6.14 Retroactive adjustments** (`REM-06`) — pays the corrections of earlier months held in the
  monthly statements (6.9), and a promotion entered late. Each closed month is computed again; the difference
  goes on the next payslip item by item, naming the month, at that month's rates. What the net pay cannot bear
  waits for the next one (`Q62`).
- [x] **6.15 Advances and internal loans** (`REM-05`) — « Paie › Prêts et avances »: a loan or an advance granted by
  ARPTC, validated, then withheld each month within the net pay until it is repaid. It can be suspended, repaid early
  or stopped (`Q63`).
- [x] **6.16 Final settlement** on exit (`REM-08`) — « Paie › Décomptes finals »: the leave not taken and the typed
  indemnities of an agent who left, validated, then paid with the month of the exit or the next one open. Every debt
  is withheld within the net pay, loans in full. After a death, the pay is left out of the transfer (`Q64`).
- [x] **6.17 Payroll registers and statutory reports** (`REM-19`, `REM-21`) — « Paie › États et déclarations »: the
  livre, the journal and the summary of a month, and the figures to declare to the CNSS, the DGI, the INPP and the
  ONEM, on screen, in PDF and in Excel, from the saved payslips (`Q65`).
- [x] **6.19 Bank loan deductions** — « Paie › Prêts et avances », « Prêt bancaire »: for an agent who changes the
  bank that receives their pay, or who dies owing a bank, what remains due on the bank's letter is withheld after the
  ARPTC's own loans, and « États et déclarations » gives each bank what to pay it (Rémunération, 2026-12-14, `Q42`).
- [x] **6.20 Payslips by email** — after each payment, every payslip generated and emailed to
  the agent's address; the sending email account and its password are set in SyRH, the
  password stored encrypted (Rémunération, 2026-12-14).
- [x] **6.18 Parallel run** — « Paie › Double paie »: the months the official payroll still pays, imported from Excel,
  compared item by item with SyRH's, each difference explained, then the switch approved by the Direction RH. Until it,
  no transfer and no payslip by email (`Q67`).
- [ ] **6.22 Bonus of a distinction** — recorded in Congolese francs, paid in USD with the salary
  (`CAR-11`), once the ARPTC answers `Q55`. Until then, typed in USD in « Éléments du mois » (6.21).

## Milestone 7 — Social

- [x] **7.1 Hospitals and providers** — reference data (`SOC-M-07`, `Q13`).
- [x] **7.2 Tariff grid** — dated versions, entered by hand or imported from Excel (`SOC-M-08`
  to `SOC-M-10`, `Q13`).
- [x] **7.3 Care vouchers** — issued only to active agents and validated dependants; emergencies entered
  after the care and validated (`SOC-M-01`, `SOC-M-02`, `SOC-M-06`, `Q68`).
- [x] **7.4 Voucher printing** — one A4 page with a verification code and its QR code, checked by Social; duplicates
  are marked (`SOC-M-03`, `Q69`).
- [x] **7.5 Voucher lifecycle** — issued, used, expired, cancelled; « invoiced » comes with 7.7; an alert before a
  voucher expires (`SOC-M-04`, `TRA-04`).
- [x] **7.6 Invoice entry and import** — line by line, by hand or from SyRH's Excel template, as the provider wrote it
  (`SOC-M-11`).
- [x] **7.7 Invoice control** — match lines to vouchers and to the tariff grid; list anomalies
  (`SOC-M-12` to `SOC-M-14`).
- [x] **7.8 Dispute statement and amount payable** (`SOC-M-15`, `SOC-M-16`).
- [x] **7.9 Medical consumption reports** (`SOC-M-17`).
- [x] **7.10 Exclusions and agent share** — no ceiling on medical cover (`SOC-M-05`, `Q12`).

## Milestone 8 — Formation

- [x] **8.1 Training catalogue and providers** (`FOR-03`).
- [x] **8.2 Sessions and participants** (`FOR-04`).
- [x] **8.3 Results and certificates** — shown in the agent's record (`FOR-05`, `FOR-07`).
- [x] **8.4 Absence link** — training is not counted as unjustified absence (`FOR-06`).
- [x] **8.5 Training plan and budget** (`FOR-01`, `FOR-02`, `FOR-09`).
- [x] **8.6 Training statistics** (`FOR-10`).

## Milestone 9 — Cross-cutting and go-live

- [x] **9.1 Document templates** — certificates and decisions generated from editable templates
  (`TRA-09`, `CAR-20`).
- [x] **9.2 List builder and exports** — PDF and Excel (`TRA-06`, `TRA-07`).
- [x] **9.3 Dashboard** — headcount, payroll mass, absenteeism, medical spend (`TRA-08`).
- [x] **9.4 Hardening** — two-factor authentication, session timeout, account lockout
  (`NF-01`, `NF-02`).
- [x] **9.5 Backups and restore test** (`NF-07`).
- [ ] **9.6 Production deployment** on ARPTC servers. Prepared on 2026-12-28 (`docs/production.md`); the installation waits for
  the server (`Q84`).
- [ ] **9.7 User training and manuals**. The manuals and the training plan are ready since 2026-12-28 (`docs/manuels`); the
  sessions wait for their dates (`Q85`).

## Backlog — after Milestone 9

Kept for the end of the version: ARPTC rarely hires consultants (product owner, 2026-12-14). The
phase keeps its number, so the specs and open questions that cite it stay right.

- [ ] **5.10 Consultants** — a register apart from the agents', like the interns' and day
  labourers', each consultancy with its dates; it ends with the « fin de consultance » exit
  reason (Rémunération, 2026-12-14). The service that keeps it is to confirm (`Q43`).

## Later

- Agent self-service portal.
- Annual evaluations (`CAR-12`) and promotion eligibility lists (`CAR-13`).
- Other social benefits (`SOC-M-19`).

## Working rules

- One phase, one branch, one reviewable change.
- A phase is done when its tests pass and the quality gates in
  [`tech-stack.md`](tech-stack.md) are green.
- If a phase turns out larger than a few days, split it here before continuing.
- Reorder freely within a milestone; do not start a milestone before the one it depends on.
