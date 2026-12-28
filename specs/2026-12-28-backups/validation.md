# Backups and restore test — validation

`feature/backups` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A backup restores: the same tables, the same number of rows | D1, D6 |
| A2 | The file on the disk is encrypted, and readable by its owner only | D2 |
| A3 | A failure of the dump, or a wrong passphrase, leaves no backup and is told | D3 |
| A4 | Thirty days and twelve months are kept, nothing else | D4 |
| A5 | A copy that fails is told, and the backup stays | D5 |
| A6 | A missing document, or one no key decrypts, fails the test | D6 |
| A7 | Each missing thing is written to the administrator, and nothing when all is well | D7 |
| A8 | The state is for the Administrateur système only | D7 |

## 3. On the walkthrough data

A backup, its test, then a real restoration by the steps of `docs/restauration.md` in a new database: every table has the same rows, and
SyRH opens a document. « Système » at 1280 and 390 px, both themes, no console error.

## 4. Definition of done

- [x] Parts 1 to 3 pass, nothing out of scope slipped in.
- [x] The documents of group 3 are up to date; **9.5** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 5. Findings

- The backup was first checked by reading its contents only: on real data, GnuPG failed because its reader had stopped. The tests, on
  a small database, did not see it. The check now reads the file to its end.
- On the walkthrough data: 127 tables, the same rows and the same content after a restoration from the copy, in 3 seconds. The time on
  the real volume is to be read at the first quarterly test.
