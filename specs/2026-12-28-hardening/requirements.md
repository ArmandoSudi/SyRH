# Hardening — requirements

Roadmap phase **9.4 Hardening**: a second factor for the sensitive profiles, a lock after repeated failures, a sign-out after
inactivity.

Branch: `feature/hardening`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `NF-01` (strong password, two-factor authentication for the sensitive profiles, lock after repeated
  failures), `NF-02` (automatic sign-out after inactivity).
- **Already in place**: a session cookie hidden from scripts, one message for every failed sign-in (0.2), the account of an agent
  who left refused (3.7), the audit log of the accounts (0.5).
- **Two doors**: the sign-in page and that of Django admin, which knew nothing of the first.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — A code from a phone application** (TOTP) **(recommended)**: it works without network, SMS or email. No new dependency:
  the standard library computes it, ReportLab draws the QR code.
- **D2 — Sensitive profiles** **(recommended)**: those who open Paie, Social or Système, and every account of Django admin. The
  right decides, not the name of the group, so a new profile that reads salaries is covered.
- **D3 — Set up at sign-in**: after the password, a sensitive account without a second factor scans the code and confirms it. No
  session is open before that. The step lasts ten minutes.
- **D4 — A code serves once**, within thirty seconds of its time.
- **D5 — A lost phone**: the Administrateur système resets the second factor in Django admin, as for a password; the next
  sign-in sets it up again. A command does the same on the server, for the administrator's own.
- **D6 — Lock** **(recommended)**: five failures in a row, password or code, lock the user name for fifteen minutes. An unknown
  name locks the same way, so the lock tells nobody which accounts exist. The administrator may unlock.
- **D7 — One door**: Django admin sends to the sign-in page.
- **D8 — Inactivity** **(recommended)**: signed out after thirty minutes without a gesture, warned one minute before; twelve hours
  at most. The server decides; the page follows the gestures, so that a long form is not lost.
- **D9 — Passwords** of twelve characters at least, for the new ones.
- **D10 — Traces**: a lock, a set-up and a reset are in the audit log, the secret masked. The secret is encrypted with the
  keys of the documents.
- **D11 — Switch**: `SYRH_DOUBLE_AUTHENTIFICATION`, on unless `DEBUG`. The test server, whose demonstration accounts are shared, turns
  it off. `SYRH_INACTIVITE` gives the minutes.

Out of scope: recovery codes; security keys; a second factor by choice; a lock by address; HTTPS (9.6).

## Open points

`Q82`, a new question: do the users of these profiles have a phone at work, and do the delays suit? The merge does not wait for it.
