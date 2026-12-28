# Production deployment — requirements

Roadmap phase **9.6 Production deployment** on the servers of the ARPTC. **This branch prepares it**: what the server needs, the
steps, and a command that says what is missing. The installation itself waits for the server (`Q84`), so 9.6 stays open in
the roadmap.

Branch: `feature/production`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `TEC-03` (three environments: test, training, production), `NF-03` (HTTPS), `NF-04` (on the servers of the
  ARPTC), `NF-06` (99 % in working hours, no planned interruption during the pay), `NF-09` (500 agents, 30 users, ten years),
  `NF-11` (from every site), `REP-05` (the data validated by each service first).
- **Already in place**: the test server, its services and `deploy/update.sh` (0.8), the backups (9.5), the sign-in (9.4).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

- **D1 — The same installation** as the test server **(recommended)**: Ubuntu, nginx, gunicorn, PostgreSQL, systemd. One way to run SyRH,
  already practised.
- **D2 — HTTPS only**: nginx holds the certificate, sends HTTP to HTTPS, and says so to the browsers for a year. A content policy lets the
  page run nothing but SyRH's own code.
- **D3 — Three environments**: `SYRH_ENVIRONNEMENT` names each; test and training say so on every page, production says nothing.
- **D4 — A version, not a branch**: production installs a tag. The script backs up before it migrates, and stops if the backup
  fails.
- **D5 — `verifier_production`** lists what is not ready: debugging, HTTPS, second factor, backups, email, demo accounts, an administrator
  with a phone.
- **D6 — No demonstration data** in production. The reference data is entered or imported, then validated by each service.
- **D7 — Going live and back** are written step by step in `docs/production.md`.

Out of scope: a second server taking over by itself; monitoring by an outside tool; the installation.

## Open points

`Q84`, a new question: the server, its name on the network, its certificate, and who installs. **9.6 waits for it.**
