# Care vouchers — requirements

Roadmap phase **7.3 Care vouchers**: Social issues a numbered voucher that sends an agent, or one of their validated
dependants, to a provider under agreement. An emergency is put in order afterwards.

Branch: `feature/care-vouchers`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-01` (a numbered voucher for an active agent or a validated dependant, anyone else
  refused), `SOC-M-02` (what a voucher carries), `SOC-M-06` (an emergency voucher issued after the care, marked as such
  and validated). `SOC-M-06` was on no roadmap phase; it joins this one **(asked)**.
- **`missions.md`**: a suspended or exited agent has no medical cover, nor have their dependants (`Q4`); a husband is not
  a dependant; a child is covered until 25; care details are for Social and the Direction RH only (principle 9).
- **What comes next**: printing (7.4), the lifecycle (7.5), and the invoice control (7.7), which looks for the voucher
  of each line.
- **Already in place**: `Agent.statut_au()`, `conjoint_a_charge()` and `enfants_a_charge()`;
  `Prestataire.convention_au()` (7.1); the validation circuit; the dated general parameters.

## Scope

### In scope **(asked)**

1. **The ordinary voucher**, issued at once by Social, without validation.
2. **The emergency voucher**, entered after the care, which counts once the author's superior has validated it.
3. **The care types**, a list kept by Social, and the **validity** in days, a general parameter.
4. **« Social › Bons de soins »**: the list, a voucher's card, the two entry forms.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Printing and the verification code | Phase 7.4 |
| Used, invoiced, expired, cancelled; the alert on an expired voucher (`TRA-04`) | Phase 7.5 |
| Exclusions and the agent's share | Phase 7.10 |
| Acts and prices on the voucher | The invoice carries them (7.6, 7.7) |
| Vouchers for interns and day labourers | `SOC-M-01` names agents and their dependants only |
| Vouchers issued before SyRH (`REP-04`) | With the data taken over at go-live |
| The dashboard card « Bons de soins émis », still a sample figure | Phase 9.3 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-23. The others are working rules.

### The voucher

- **D1 — One row per voucher, `BonDeSoins`**: a number, the agent, the beneficiary, the provider, the care type, the
  issue date, the last day of validity, who issued it, and whether it is an emergency.
- **D2 — The number is `BS/26/00001`**: the year of issue, then a sequence that restarts each year. SyRH gives it when
  the voucher is saved, under a lock, so that two vouchers issued together never share one. It is never typed, changed or
  reused.
- **D3 — The beneficiary is the agent, their wife or one of their children**, by a link to the dependant's own record.
  A constraint allows one dependant at most, and the dependant must be the agent's.
- **D4 — The voucher keeps the names it was issued with**: agent and matricule, beneficiary, relationship and date of
  birth, provider, care type. A later correction of the record does not change a paper already handed out (7.1, D5).
- **D5 — An issued voucher never changes** and is never deleted. Until 7.5 brings cancellation, a mistaken one stays in
  the list.

### Who may receive one

- **D6 — The agent is « En activité » on the day**: a validated contract in force, neither suspended nor exited. This
  holds for their dependants too.
- **D7 — A dependant is validated and still dependent on the day**, as `conjoint_a_charge()` and `enfants_a_charge()`
  say. No other rule decides.
- **D8 — The provider is under agreement on the day**, as `convention_au()` says.
- **D9 — The day** is the issue date for an ordinary voucher, the day of the care for an emergency.
- **D10 — A refusal gives its reason in French**: suspended, exited, dependant not validated, age limit reached,
  agreement ended. The server decides; the form only offers what it would accept.

### The care type and the validity

- **D11 — `TypeSoin`, a short list kept by Social and its chef**: a name, and whether it is still offered. A type is
  closed, never deleted. It starts with Consultation, Hospitalisation, Maternité, Analyses, Imagerie, Médicaments,
  Soins dentaires and Optique, all editable.
- **D12 — The validity is a general parameter**, « Validité d'un bon de soins », 1 to 90 days, 30 at the start. The
  issue date is the first day. The last day is saved on the voucher, so a new value changes no earlier one.
- **D13 — A voucher never outlasts a right already known to end**: its last day is brought back to the last day covered
  by the agreement, the contract, a validated exit or suspension, a validated end of dependant status or the child's age
  limit. The form says why.

### The emergency

- **D14 — An emergency voucher carries the day of the care and a reason (asked)**. The day of the care is today or
  earlier. It covers that day only, so D12 does not apply.
- **D15 — It goes through the circuit (asked)**, as a new kind of operation, « Bon d'urgence », validated by the
  author's superior. The approval by the Direction RH is off, and can be set like the others'.
- **D16 — It counts only once validated.** Rejected, its author corrects it and submits it again under the same number;
  D5 applies from its validation. The rules D6 to D8 are checked at each submission and at the validation.
- **D17 — An ordinary voucher needs no validation (asked)**: a patient must not wait for a signature. This departs from
  the table of circuits in `questions-ouvertes.md`, section 6, which phase 7.3 corrects.
- **D18 — One reading says which vouchers count**: ordinary ones, and validated emergencies. Phases 7.4 to 7.9 use it.

### Access and record

- **D19 — Same rights as the providers (7.1)**: Social and its chef issue, the Direction RH reads, everyone else gets a
  403.
- **D20 — The circuit shows no care detail outside Social.** Everyone with the module Agents can open an operation today.
  For a « Bon d'urgence », only the readers of Social, its author and those who may decide on it can open it or read its
  reasons.
- **D21 — Audited under the module Social**: the vouchers, the care types, and the operation and decisions of an
  emergency, which the log would otherwise file under Agents, where the Auditeur reads.
- **D22 — Nothing about care appears in the agent's record**, its timeline included.

### Screens

- **D23 — « Social › Bons de soins »** lists the vouchers, newest first, by page. The server filters by period,
  provider, care type, emergency and text on the number, the names and the matricule. The number of queries does not
  grow with the vouchers.
- **D24 — « Nouveau bon »**: find the agent, choose the beneficiary among those covered, the provider and the care type;
  the last day of validity shows before issuing. An agent who is not covered is named with the reason.
- **D25 — « Bon d'urgence »** adds the day of the care and the reason, and offers who was covered on that day.
- **D26 — A voucher's card** shows all it carries and, for an emergency, where it stands in the circuit.

### Demo data and documentation

- **D27 — `create_demo_bons`**: vouchers for agents, wives and children at several providers, and emergencies waiting,
  validated and rejected. Refused without `DEBUG`; run twice, it changes nothing the second time.
- **D28 — The documents**: user guide with screenshots, role matrix, `tech-stack.md`, the circuits table (D17), `Q68`,
  and the roadmap, where `SOC-M-06` joins 7.3.

## Open points

Grouped in a new question, `Q68`. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| How long is a voucher valid? | 30 days (D12) |
| Which care types does the ARPTC use? | The list of D11 |
| Must an emergency be reported within a set time, and with which document? | No limit and no document: a reason is enough |
| Is an emergency at a provider without an agreement covered? | No (D8) |
| Does the current paper voucher have a numbering to continue? | No, SyRH starts its own (D2) |
| Is a voucher already issued still honoured when the agent is suspended or leaves before it is used? | To settle in 7.5; this phase only applies what is known on the day of issue (D13) |

## Findings

- **F1 — A superior who does not open Social** sees an emergency only while they may decide on it. The « Suivi » of the
  Direction RH shows every emergency, since it opens Social (D20).
- **F2 — Only its author corrects a rejected emergency**, as for every operation of the circuit; a colleague enters a new
  one (D16).
- **F3 — The day of the care may not follow the day of entry**, also when the correction comes later: the voucher keeps
  the day it was first entered (D14, D16).
- **F4 — An agreement that ends on 31 December shortens every voucher of December** until next year's one is recorded.
  This is D13 as written; Social should renew the agreements early (`Q13` asks how they renew).
- **F5 — The demo Service Social had nobody**: `create_demo_bons` hires an assistant and a chef, this month so that no
  earlier pay changes, and links the two demo accounts to them. It must run after the pay commands (D27).
- **F6 — Volume**: with 20,000 vouchers for 500 agents, a page takes 25 ms at most, a search under 0.1 s, an issue
  30 ms.
