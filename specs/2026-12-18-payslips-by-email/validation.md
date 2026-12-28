# Payslips by email — validation

How to know phase 6.20 is done and `feature/payslips-by-email` can be merged. All parts must pass **(asked)**:
quality gates, the worked cases, automated tests for every acceptance criterion, the access checks, the migration on
existing data, the volume check and the browser walkthrough.

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip: backend tests, `ruff check` and
`ruff format --check`, `makemigrations --check`, `npx vitest run`, `npm run lint`, `npm run build`.

## 2. Worked cases **(asked)**

December 2026 is approved with five payslips: A and B have an address, C has none, D died in December, E left in
December and has an address. The tests send through Django's in-memory mailer, or a local test SMTP server where the
case says so.

| # | Case | Emails sent | Outcomes |
| --- | --- | --- | --- |
| K1 | The settings saved, then read back | — | The password is not in the answer, « défini » is |
| K2 | A test email to a local SMTP server, with the right password | 1 | « Envoyé » |
| K3 | The same with a wrong password | 0 | The server's refusal shown, no password in it |
| K4 | December sent | 3: A, B, E, each with its PDF | A, B, E envoyé; C sans adresse; D décédé |
| K5 | K4, then sent again | 0 | Unchanged |
| K6 | K4, C given an address, then « Renvoyer » | 1: C | C envoyé |
| K7 | December sent while the server refuses B | 2: A, E | B échec with the answer; « Renvoyer » then sends B only |
| K8 | December sent with the server unreachable | 0 | All three échec; a resend once it answers sends three |
| K9 | November submitted but not approved | Refused | Nothing recorded |
| K10 | No settings saved, `EMAIL_URL` set | The digest and the payslips go through `EMAIL_URL` | — |
| K11 | Settings saved | The digest of the alerts goes through them | — |

## 3. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | The password is stored encrypted: the column holds no clear text, and decrypts with the first or an older key | D2 |
| A2 | No API answer, audit entry, log line or error message holds the password | D2, D4 |
| A3 | An empty password keeps the old one; « effacer » removes it | D2 |
| A4 | A change of settings is used by the next email, without restarting the worker | D5 |
| A5 | The email: address, subject, text without amount, the PDF identical to the download | D7, D12 |
| A6 | Starting a sending returns at once and queues one task; a second start of the same month queues nothing | D9 |
| A7 | The report gives the outcomes and never an address, for every profile | D13 |
| A8 | The audit log records each sending and resend with its counts | D16 |
| A9 | The number of queries of a sending and of the report does not grow with the agents | D17 |

## 4. Access checks

| Profile | Messagerie | Send, resend | Report |
| --- | --- | --- | --- |
| Administrateur système | Read, change, test | 403 | 403 |
| Rémunération, its chef | 403 | Yes | Yes |
| Direction RH | 403 | 403 | Yes |
| Auditeur, other profiles | 403 | 403 | 403 |

## 5. Migration on existing data

Demo data made by `main` (`create_demo_*` up to `decomptes`), then `migrate` on the branch: the payslips are unchanged,
nothing is sent, the digest still goes through `EMAIL_URL`. A second `migrate` changes nothing; the demo commands run
twice change nothing the second time.

## 6. Volume check **(asked)**

500 fictional agents with an address and an approved month, sent to a local test SMTP server: the request answers in
under a second, all 500 emails arrive in under 5 minutes, each with its own PDF, and the report reads in under a second.
The database is deleted afterwards.

## 7. Browser walkthrough

1. As the Administrateur système: « Messagerie », enter the local test server, send a test email to a wrong then a right
   password; « Système » shows SyRH's settings in force.
2. As Rémunération: an approved month, « Envoyer les bulletins par courriel », the confirmation, the report once the
   worker is done; an address added by Administration du personnel, then « Renvoyer ».
3. Open the emails received by the test server: subject, text, the PDF.
4. As the Direction RH: the report, no button. As the Auditeur: nothing.
5. At 1280 and 390 px, in both themes.
