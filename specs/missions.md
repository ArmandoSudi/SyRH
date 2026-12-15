# Mission

SyRH is the HR management system of the ARPTC (Autorité de Régulation de la Poste et des
Télécommunications du Congo). It follows every agent from hiring to exit and lets the five HR
services work from the same data instead of re-keying it between them.

Stakeholder input lives in [`docs/cahier-des-charges-sirh-arptc.md`](../docs/cahier-des-charges-sirh-arptc.md).
Unanswered business rules live in [`docs/questions-ouvertes.md`](../docs/questions-ouvertes.md).
Requirement IDs below (`SOC-01`, `CAR-06`, ...) refer to the cahier des charges.

## Who it serves

| Service | What it does in SyRH |
| --- | --- |
| Gestion de carrière | Creates the agent at hiring, records promotions, suspensions and exits |
| Administration du personnel | Records attendance, absences, overtime, dependants, interns, day labourers |
| Rémunération | Computes payroll from data validated by the other services, explains every pay variance |
| Social | Issues care vouchers and checks the hospital's monthly invoice against them |
| Formation | Records the training each agent receives |

For now only the staff of the Direction des Ressources Humaines use SyRH (2026-11-26).

Supporting roles: HR heads of bureau and service and the HR directeur (validation), HR management (approval, dashboards), internal
audit (read-only), system administrators (accounts and settings, no access to pay amounts).

## The agent lifecycle we cover

1. **Hiring** — record, contract, assignment, grade.
2. **Professional evolution** — promotions, interim assignments, seniority, training.
3. **Social evolution** — wife and children, on proof of a civil-status document.
4. **Day to day** — attendance, absences, overtime, medical care, monthly pay.
5. **Suspension** — mise en disponibilité (2 years, renewable once) and détachement.
6. **Exit** — retirement at 30 years of career or 65 years of age, whichever comes first;
   death, licenciement, révocation, inaptitude, the end of a CDD or of a contract during
   probation, or resignation. Interns and consultants leave at the end of their internship or
   consultancy.

## MVP goal

**One reliable, historised agent record shared by all five services.**

The MVP is done when Gestion de carrière and Administration du personnel can keep the complete
file of every agent in SyRH — identity, contract, grade and position history, dependants,
supporting documents — and any service can trust it as the single source of truth.

Payroll, care vouchers and training are built afterwards, on top of that record. We would rather
ship a narrow system with a sound data model than a broad one whose data cannot be trusted.

## Principles

These decide trade-offs when the spec is silent.

1. **The database is the product.** Model the domain carefully before building screens. Every
   table has constraints that make invalid states unrepresentable where practical.
2. **One source of truth.** A fact is stored once, in the module that owns it. Other modules read
   it; nobody copies it.
3. **History is never overwritten.** Anything that evolves (grade, function, salary, assignment,
   civil status) is stored as dated records. An event has an effective date distinct from its
   entry date (`SOC-02`, `SOC-03`).
4. **No proof, no validation.** An event that rests on a document cannot be validated without the
   scanned document attached (`SOC-04`, `ADM-14`).
5. **Who enters does not validate.** Data that affects pay goes through entry, validation, then
   integration (`TRA-01`).
6. **Rules are parameters, not code.** Pay scales (by grade), the IPR brackets and rates,
   contribution rates, allowance amounts, the school bonus by grade, age limits, durations, the
   number of children receiving the school bonus, banks, functions, pay items, confidential
   document types and the approval steps of each operation are reference data that HR
   maintains (`REM-23`, `NF-12`).
7. **Everything is traceable.** Every create, update, validation and deletion is logged with
   author, time, old and new value (`TRA-10`).
8. **Nothing is physically deleted.** Agents who leave are deactivated and archived (`CAR-19`,
   `NF-13`).
9. **Least privilege.** A user sees only what their role needs. Salaries are visible to
   Rémunération and HR management only; care details to Social and HR management only
   (`SOC-M-20`, extended to HR management by the stakeholders on 2026-11-17). Internal audit
   reads neither. An agent's address and phone numbers are visible to HR management only
   (stakeholders, 2026-11-26); SyRH emails each payslip to the agent's address without showing
   that address to Rémunération.
10. **French first.** Interface, documents and domain vocabulary are in French; code and
    technical documentation are in English.

## Fixed business rules

Settled by stakeholders; do not re-open without them. Rules dated 2026-11-26 come from the
answers recorded in [`docs/questions-ouvertes.md`](../docs/questions-ouvertes.md); rules dated
2026-12-14 come from a meeting with Rémunération.

| Rule | Value |
| --- | --- |
| Proof for a wife | Marriage certificate |
| Husband of a female agent | Not a dependant |
| Proof for a child | Birth certificate |
| Child age limit | 25 years completed, no extension for studies; a child who marries is no longer covered (2026-11-26) |
| Number of children | No maximum as dependants; at most 6 per agent receive the school bonus (2026-11-26) |
| Start of the 30-year career count | Hiring date at ARPTC |
| Détachement | Counts toward the 30 years; no pay or benefits, for the agent and dependants |
| Mise en disponibilité | 2 years, renewable once; no pay or benefits, for the agent and dependants; seniority suspended, so it does not count toward the 30 years (2026-11-26) |
| Pay currency and method | USD only, by bank transfer |
| Gross total on the payslip | Includes the seniority bonus |
| Pay (prestation) | Base salary + transport; transport counts as an expense incurred by the agent (2026-12-14) |
| Unjustified absence | A month of pay is 26 days; x days of unjustified absence deduct (base salary + transport) / 26 × x (2026-12-14) |
| Overtime hourly rate | Monthly base salary / 26 days / 8 hours; the hours are a parameter. Working rule until the ARPTC confirms it (2026-12-15, `Q52`) |
| IPR | On the base salary only; the rate of the bracket the base salary falls in applies to the whole base salary (for example 0–400 USD: 10 %, 401–800 USD: 12 %); HR sets the brackets and their rates (2026-12-14) |
| Union dues | 2 % of the base salary (2026-12-14) |
| CNSS | The agent pays 5 % of the base salary; ARPTC pays the employer share on top (2026-12-14) |
| Family allowances | 20 USD for each dependent child and 30 USD for the wife, added to the pay; the amounts are parameters (2026-12-14) |
| Internal loan | ARPTC lends to an agent; SyRH deducts the repayment from the pay each month over the agreed period until the loan is repaid (2026-12-14) |
| Bank loan | When an agent dies before repaying a bank loan, or changes the bank that receives their pay, SyRH deducts what remains due from their pay and ARPTC pays the bank directly (2026-12-14) |
| Payslip delivery | After each payment SyRH generates every payslip and emails it to the agent's address; HR sets the sending email account and its password in SyRH (2026-12-14) |
| Maternity leave | 3 months; transport component not paid (2026-11-26) |
| Sick leave | 1 day to 6 months; salary deduction over the period, its extent still to confirm (`Q8`) |
| Attendance | No time-clock interface: Administration du personnel enters the days of absence (2026-11-26) |
| Sites | All ARPTC sites |
| Exit reasons | Retirement, death, licenciement, révocation, inaptitude, end of a CDD (rupture de contrat CDD), end of a contract during probation; for interns the end of the internship, for consultants the end of the consultancy (2026-12-14); resignation still to confirm (`Q2`) |
| Matricule | Generated at hiring as `AR/0000/25` (sequence, last two digits of the hiring year), editable by HR (2026-11-26) |
| Salary components | All depend on the grade; the seniority bonus is the annual bonus (prime d'annuité), with a scale by grade (2026-11-26) |
| School bonus | Once a year, usually in September or October, for each dependent child, at most 6 per agent; a flat amount by the parent's grade that HR sets (2026-11-26, 2026-12-14) |
| CNSS while affiliation is pending | Employee share is zero, then regularised (2026-11-26) |
| Medical cover | No ceiling (2026-11-26) |
| Bank transfer file | Excel with the columns name, account number, amount (2026-11-26) |
| Functions | Attaché de bureau, chef de bureau, chef de service, directeur; editable in SyRH (2026-11-26) |
| Validation | By the author's superior: chef de bureau for an attaché de bureau, chef de service for a chef de bureau, directeur for a chef de service; the directeur makes no entry, being in charge of all of HR; the level comes from the author's function (directeur > chef de service > chef de bureau > attaché de bureau); approval by HR management is configurable per type of operation (2026-11-26) |
| SyRH users | For now, only the staff of the Direction des Ressources Humaines (2026-11-26) |
| Organisation chart | At ARPTC a département is a direction: no separate département level; bureaux are missing from the chart and HR adds them by hand (2026-11-26) |
| Expected headcount | 500 agents, 30 interns, 20 day labourers, 30 SyRH users (2026-11-26) |

## Out of scope

- General accounting and treasury: SyRH exports files, it does not keep the books.
- Recruitment before hiring: job postings, candidate selection.
- Medical records: only what is needed to check invoices.
- Agent self-service portal: planned for a later version.

## What success looks like

- An HR officer finds any agent and reads their full dated history on one screen.
- No service keeps a parallel spreadsheet for data SyRH owns.
- Any figure on a payslip can be traced to a validated event and its supporting document.
- Upcoming deadlines (end of probation, retirement, child turning 25, end of suspension) are
  flagged before they happen, not discovered after.
