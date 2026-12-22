# Payslips by email — requirements

Roadmap phase **6.20 Payslips by email**: once a month's pay is approved, SyRH emails each agent their payslip, through
a mail account set in SyRH, its password stored encrypted. The phase also adds the mail settings that every email of
SyRH uses.

Branch: `feature/payslips-by-email`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `REM-18` (the individual payslip in PDF, « avec envoi possible par courriel »), `REM-29`
  (the payslip model, for one agent or the whole staff), `TRA-04` (alerts by email).
- **Fixed rule, 14 December 2026** (`missions.md`): after each payment SyRH generates every payslip and emails it to the
  agent's address; HR sets the sending email account and its password in SyRH.
- **Fixed rule, 26 November 2026** (`missions.md`, principle 9): an agent's address and phones are seen by HR management
  only; SyRH emails each payslip **without showing that address to Rémunération**.
- **Already in place**: the payslip PDF of a closed month, for one agent or all (6.11); the agent's `courriel` in their
  contact details (`Coordonnees`, 5.x); the daily digest of the alerts, sent by the worker through Django's `MAILERS`
  built from `EMAIL_URL` (4.4); the Fernet keys that encrypt the documents (`SYRH_DOCUMENT_KEYS`).
- **Missing**: the mail account can only be set in the server's environment, by whoever deploys; nothing sends payslips.

## Scope

### In scope **(asked)**

1. **The mail settings**, « Administration › Messagerie », for the Administrateur système: the server, its port and
   security, the account and its password (stored encrypted), the sender; a test email. Every email of SyRH uses them,
   the daily digest included; `EMAIL_URL` stays the fallback.
2. **Sending the payslips of an approved month**, on a button of Rémunération: one email per agent with the official PDF
   attached, sent by the worker.
3. **A report per month**: for each agent, sent, without address, or failed with the reason; a resend of what is left.
4. **Demo data**, the user guide, the deployment guide and the wrap-up.

### Out of scope

- Sending without a button, as soon as the closing is approved (not chosen, **asked**).
- A password on the PDF, an editable text of the email, a copy of each email kept in SyRH.
- An agent choosing not to receive it, or a second address; the payslips of interns and day labourers.
- OAuth sign-in to the mail server (Microsoft 365, Google): only a user name and password.
- Showing the payslips to the agents themselves.

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-18. The others are working rules, each in
one place in the code.

### The mail settings

- **D1 — One set of settings, in SyRH (asked)**: the server's host, its port, its security (none, STARTTLS or SSL), the
  account's user name and password, the sender's address and name. Saved, they replace `EMAIL_URL` and
  `DEFAULT_FROM_EMAIL` for every email SyRH sends. Without them, the environment's settings stay in force, then the
  console, as today.
- **D2 — The password is stored encrypted** with the keys of the documents (`SYRH_DOCUMENT_KEYS`, the first one
  encrypting). No answer of the API ever holds it: it says only whether one is set. Leaving it empty keeps it; a
  button clears it. It is never written to the audit log, the worker's log or an error message.
- **D3 — A test email** to an address typed by the administrator, their own by default, with the settings on the
  screen, saved or not. The page shows « Envoyé » or the server's answer (authentication refused, server unreachable,
  certificate refused). It waits 30 seconds at most.
- **D4 — Only the Administrateur système** reads and changes them. Each change is in the audit log, module Système, the
  password as « modifié » only.
- **D5 — The settings take effect at once**, for the next email, the worker included: they are read when an email
  leaves, never kept from the start of the process.

### Sending the payslips

- **D6 — A month whose closing is approved (asked)**: « Envoyer les bulletins par courriel » in the month's detail, in
  « Paie › Périodes ». Its confirmation gives how many payslips will leave and how many agents have no address, never
  the addresses. Before approval there is no button.
- **D7 — One email per payslip of the month**: to the `courriel` of the agent's contact details, with the official PDF
  of 6.11 attached (`bulletin-<matricule>-<mois>.pdf`, the same as the download). Subject « Bulletin de paie —
  décembre 2026 »; a short text in French, signed by the ARPTC, with no amount in it. The agents who left this month
  are included.
- **D8 — Not to a deceased agent**: their payslip goes with the final settlement to their heirs, outside SyRH (6.16).
  The report says « décédé ».
- **D9 — Sent by the worker**: the request returns at once; a task sends the month, one connection to the server,
  one email at a time. Several months may wait; the same month is never sent twice at once.
- **D10 — Never twice**: SyRH records the outcome for each agent of the month: « envoyé » with the time, « sans
  adresse », « décédé », or « échec » with the server's answer. A sending again leaves alone what was sent.
- **D11 — Resend**: « Renvoyer » sends again the failures and those without an address who have one now. A failure
  does not stop the others; a server that cannot be reached marks the rest « échec » with its answer.
- **D12 — A month stays as it was approved**: the PDF is made from the saved payslip, as the download. A correction
  goes into a later month and its own payslip.

### What is shown

- **D13 — The report of the month**, in its detail: counts by outcome, then one row per agent: name, matricule,
  outcome, time, the server's answer for a failure. **Never the address** (principle 9).
- **D14 — « Messagerie »** shows the settings, whether a password is set, and when and by whom they were last
  changed; « Système » says whether emails go through SyRH's settings, the environment or the console.

### Access

- **D15 — Rémunération and its chef** send and resend, and read the report; the Direction RH reads it. The
  Administrateur système sets the mail, without seeing any payslip. Nobody else sees anything.
- **D16 — In the audit log**: who started each sending and resend, for which month, with its counts; each outcome is
  kept on the month.
- **D17 — The number of queries is fixed**, whatever the number of agents; 500 payslips leave in under 5 minutes.

## Findings

- **Volume** (500 agents with an address, an approved month, a local test SMTP server): the request answers in 0.12 s,
  the 500 emails leave in 38 s through one connection, each with its own PDF, and the report reads in 0.04 s, about
  100 KB, with no address in it. Each email weighs about 330 KB, mostly the logo of the header: 167 MB for 500. A
  mail server with a size or hourly limit may need the logo lighter.
- **Migration** on `main`'s demo data: the payslips and their lines are byte-for-byte the same; a second `migrate`
  changes nothing; nothing is sent until « Messagerie » is set. Run twice, `create_demo_envois` changes nothing;
  `create_demo_calcul` records one alert run each time, as before this phase.
- **Walkthrough**: the test message with a wrong then a right password, the sending, the report, an address added then
  « Renvoyer » sending only that one, the email's subject, text without amount and PDF, the Direction RH reading
  without the button, the Auditeur refused; at 1280 and 390 px in both themes. On a phone, the time goes under the
  outcome so the table fits.
- **Tests**: 2,279 backend tests (16 for the sending, 17 for « Messagerie »), 635 frontend tests.

## To confirm with the ARPTC

- **`Q66` — Payslips by email.** Which mail server and account will send them, and from which address? Should the PDF be
  protected by a password? Are the payslips of a deceased agent sent to someone? Should an agent be able to refuse
  them?

## Risks

- **A wrong address sends a payslip to someone else**: the address is that of the contact details, which HR management
  keeps. The report counts « sans adresse » but cannot tell a wrong one.
- **The PDF travels unprotected** once it leaves the mail server; `Q66` asks whether to protect it.
- **A mail server that limits the emails per hour** fails the rest: they stay « échec » and are resent later.
- **Losing `SYRH_DOCUMENT_KEYS` loses the password**: it is typed again, like a lost document.
