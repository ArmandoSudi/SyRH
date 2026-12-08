# Interns — requirements

Roadmap phase **5.8 Interns**: a register of interns separate from the agents', the alert before an
internship ends, the certificate, the month's allowances and the hiring of an intern without typing
their identity again (`ADM-19`, `ADM-20`, and for interns `ADM-22`, `ADM-23`). Eighth phase of
Milestone 5.

Branch: `feature/interns`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-19`: identity, school, internship type, host service, supervisor, dates, any allowance;
  - `ADM-20`: alert before the end, and the certificate (attestation de stage);
  - `ADM-22`: send pay the month's internship allowances;
  - `ADM-23`: registers separate from the agents', with a way to become an agent without retyping.
- `ADM-22` and `ADM-23` were on no roadmap phase. Their part on interns joins this one **(asked)**;
  their part on day labourers goes to 5.9.
- **Size** (`Q15`): about 30 interns. **Currency**: pay is in USD only (`REM-11`).
- **Already in place**: the validation circuit, whose operations are about an agent or a month; the
  alert engine, whose alerts are about an agent; encrypted documents, filed under an agent;
  « Engager un agent »; the print styles.

## Scope

### In scope

1. Internship types, interns, internships, their extension, early end and cancellation.
2. The « Stagiaires » pages and the interns' documents.
3. The end-of-internship alert and the certificate.
4. The month's allowances, and hiring from the register.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Editable certificate text | 9.1 |
| Day labourers | 5.9 |
| Paying the allowances, bank accounts of interns | Milestone 6 |
| Absences and presence of interns | Not planned; `ADM-08` is about agents |
| Internship applications, evaluation grids | Not planned |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-08.

### The register

- **D1 — An intern and their internships.** An intern is a person: name, postnom, first name, sex,
  date and place of birth, nationality, phone and email. One intern may do several internships, one
  at a time. Interns have no matricule and are never in the agents' lists, counts or pay.
- **D2 — An internship**: type, school, field of study (optional), host unit, supervisor, first and
  last day, monthly allowance (optional). The supervisor is an agent in service on the first day.
- **D3 — Types (asked)** are a dated list in Référentiels, « Types de stage », seeded with « Stage
  académique » and « Stage professionnel », changed by the reference editors. The school is typed,
  with the names already used suggested.
- **D4 — No second file for the same person.** At entry, interns with the same name and date of birth
  are shown first, to add an internship to their file instead.

### The circuit **(asked)**

- **D5 — A new internship is validated** by the author's superior: operation type « Stage ». A draft
  or rejected one is corrected; a validated one is not. The intern's identity is corrected while no
  internship is validated or awaiting validation; afterwards only the phone and email change freely,
  and any other correction is made by the chef or the Direction RH. All of it is audited.
- **D6 — Extension and early end** are a change of the last day, with a reason, validated the same
  way: operation type « Prolongation ou fin de stage ». One change at a time may be pending. The
  first dates are kept.
- **D7 — Cancellation.** A validated internship that did not take place is cancelled with a reason,
  unless its certificate was issued. Nothing is deleted.
- **D8 — Status**, computed: « Brouillon », « Soumis », « Rejeté », « À venir », « En cours »,
  « Terminé », « Annulé ».

### Pages

- **D9 — « Stagiaires » in the menu (asked)**: the internships, filtered by name, school, host unit
  (sub-units included), type and status; « Ajouter un stagiaire ».
- **D10 — The intern's page**: identity, internships with their changes, documents, and the actions
  open to the reader.
- **D11 — Documents (asked)** are optional: PDF, JPEG or PNG, encrypted on disk as for agents, with
  a title. A wrong one is withdrawn with a reason, never deleted.

### Alert and certificate

- **D12 — The alert « Fin de stage »** opens 30 and 7 days before the actual last day of a validated
  internship. It goes to Administration du personnel, its chef and the Direction RH, who can change
  its lead times as for the others. An extension moves it; a cancellation closes it.
- **D13 — The certificate (asked)** is an A4 page printed from SyRH: the intern, the school, the
  type, the host unit, the actual dates, the place, the date and room for the signature of the
  Direction RH. Its text is fixed in this phase. The allowance is not on it.
- **D14 — When.** For a validated internship, from its actual last day, with no change pending. The
  first issue gives it a number, « ATS/2026/0001 », one series per year, and keeps the date and the
  author. Printing again gives the same certificate.

### Allowances **(asked)**

- **D15 — The amount** is per month, in USD, with two decimals. Like the dates, it does not change
  once validated.
- **D16 — The month's list**, « Primes du mois »: each validated internship with an allowance and
  days in the month. A full month gives the full amount; a partial one, the amount × calendar days
  of internship ÷ days of the month, rounded to the cent. It is live, with its total and an Excel
  file. Nothing is frozen until pay takes it over (Milestone 6).

### Hiring **(asked)**

- **D17 — « Engager »** on the intern's page opens « Engager un agent » with the identity and contact
  details filled in. Saving links the intern to the new agent, whose fiche and whose intern's page
  link to each other. The agent's matricule, contract and circuit are those of any hiring.
- **D18 — Once only.** An intern linked to an agent cannot be hired again or get a new internship. The
  first contract starts after the last day of their last validated internship. The interns'
  documents stay in the interns' register.

### Access

- **D19.** Administration du personnel and its chef enter, correct, change, cancel and issue
  certificates. Whoever opens Agents reads the register. Amounts and « Primes du mois » are read by
  Administration du personnel, Rémunération, their chefs and the Direction RH; documents, phone and
  email by Administration du personnel, its chef and the Direction RH. « Engager » needs the right to
  hire; it passes the phone and email on to whoever holds it.

## To confirm with the ARPTC

- **The certificate**: its wording, its number, who signs it.
- **The types of internship**, and any maximum duration.
- **A partial month** (D16): pro rata by calendar days is an assumption.
- **The allowance**: whether the Direction RH must approve it.

## Findings

- **The certificate is printed from live data.** Its number, date and the internship's dates are fixed
  once issued, but a name corrected later by the chef or the Direction RH, or a renamed unit, shows
  on the next printout. Editable templates (9.1) can keep a copy.
- **An issued certificate cannot be withdrawn**, and it blocks cancellation and any new last day.
- **Hiring waits for the circuit**: an intern with an internship or a change awaiting validation is not
  hired yet. Drafts and rejected internships do not count, and can no longer be submitted afterwards.
- **The link stays when the hiring is rejected**: the same hiring is corrected and submitted again. Its
  contract is then checked again against the last internship.
- **A phone or email passed on makes an address necessary**: an agent's contact details need an address
  and a town, which the interns' register does not hold.
- **Alerts may now be about an intern.** The « Agent » column of « Alertes » and of the daily email is
  now « Personne ».
