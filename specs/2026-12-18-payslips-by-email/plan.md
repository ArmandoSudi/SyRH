# Payslips by email — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The mail settings

1. A single `ParametresMessagerie` (host, port, security, user, encrypted password, sender address and name), with the
   encryption of the password by the keys of the documents (D1, D2).
2. A mailer that reads them when an email leaves, else `EMAIL_URL`, else the console; the daily digest goes through it
   (D1, D5).
3. API for the Administrateur système: read, save, clear the password, send a test email; audit without the password
   (D2 to D4).
4. « Administration › Messagerie »: the form and the test; « Système » says which settings are in force (D14).

## 2. Sending the payslips

1. `EnvoiBulletin`: one outcome per agent and month (envoyé, sans adresse, décédé, échec), never twice (D10).
2. The email of an agent: address, subject, text, the PDF of 6.11 (D7, D8, D12).
3. The worker's task for a month, one connection, the outcomes, the resend; a month never sent twice at once (D9, D11).
4. API: start a sending or a resend of an approved month, read its report without addresses (D6, D13, D15, D16).

## 3. The screens in Paie

1. The month's detail in « Périodes »: the button, its confirmation with the counts, the report and its resend (D6,
   D13).
2. Who sees what (D15).

## 4. Demo data, guide and wrap-up

1. Demo: mail settings pointing to a local test server, the courriel of the demo agents, a month sent with one failure
   and some without address. Run twice, it changes nothing.
2. User guide with screenshots, `docs/deployment.md` (« Email »), `Q66`, role matrix, `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
