# Backups and restore test — requirements

Roadmap phase **9.5 Backups and restore test**: a backup every day, a copy elsewhere, and the proof every quarter that it restores.

Branch: `feature/backups`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `NF-07` (daily automatic backup, off-site copy, quarterly restore test, one day of loss at most, back in
  less than eight hours), `NF-03` (salaries and medical data encrypted at rest), `NF-04` (on the servers of the ARPTC).
- **To save**: the PostgreSQL database and the scanned documents, already encrypted on the disk (2.6). The two are only useful
  together, and with `SYRH_DOCUMENT_KEYS`.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — What**: `pg_dump` of the whole database, then the documents. In that order, every document the database names is in the copy.
- **D2 — Encrypted**: the database is encrypted by GnuPG with a passphrase before it reaches the disk. The documents are as they
  are stored.
- **D3 — Read again at once**: a backup counts only once decrypted and its table of contents read.
- **D4 — Kept** **(recommended)**: the last thirty days, and the first of each month for a year. The documents are never
  removed from the copy.
- **D5 — Elsewhere**: `rsync` over SSH to a machine of the ARPTC on another site. Nothing is removed there. Without that machine the
  backup is made, and SyRH says that it has no copy.
- **D6 — The test**: the last backup, or one brought back from the other site, is restored in a database of its own, then removed.
  It passes when every table is back, every document named is there, and a sample of them decrypts. It is timed.
- **D7 — Seen**: « Système » shows the last backup, its copy and the last test. Every morning, an email goes to the
  Administrateur système when something is missing: a backup of less than 26 hours, its copy, a test of less than 100 days.
- **D8 — When** **(recommended)**: the backup at 01:30, the check at 07:00, the test on the 5th of January, April, July and October.
- **D9 — The real restoration** stays by hand, step by step in `docs/restauration.md`: a decision nobody should automate.

Out of scope: continuous archiving of the database (a loss of minutes instead of a day); a spare server.

## Open points

`Q83`, a new question: which machine, on which site, takes the copy, and who keeps the passphrase and the document keys? The merge
does not wait for it; going live does.
