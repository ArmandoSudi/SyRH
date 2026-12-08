# Day labourers — plan

Task groups for roadmap phase 5.9, in this order **(asked)**:

1. the register and its validation;
2. the pages and documents;
3. the days worked and the statement;
4. hiring;
5. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The register and its validation

1. Move what the interns' register and this one share (identity checks, documents, change of last
   day) into code both use, where that stays simpler than two copies. The interns' tests must pass
   unchanged.
2. A new app, `journaliers`: the person, the engagement and its changes, audited, never deleted
   (D1 to D7).
3. Operation types for the engagement and its change, about no agent, and their rules, off; shown in
   « Validations » (D4, D5).
4. The API and the roles (D17, D18).
5. Tests (validation A1, A4).

## 2. The pages and documents

1. Documents, on the interns' checks and encrypted storage (D8).
2. `features/journaliers`: the list, the entry dialog with its duplicate check, the person's page; the
   menu entry. Components shared with `features/stagiaires` where they fit.
3. Specs.

## 3. The days worked and the statement

1. The days worked, with their checks, and the grid's API: read a month, save it all or nothing (D9,
   D10).
2. The statement: submission, frozen lines, month order, rejection, corrections, Excel (D11 to D14).
3. The « Jours prestés » page: the grid, the totals, the corrections, the statement's status.
4. Tests (validation A2) and specs.

## 4. Hiring

1. `engager()` accepts a day labourer as it does an intern; the fiche and the person's page link to
   each other (D15, D16).
2. Tests (validation A3) and specs.

## 5. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_journaliers`: engagements in progress, finished and awaiting validation; last month
   sent, with one late correction; this month partly ticked. Added to the demo loop in
   `docs/deployment.md`; a demo test.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.9 in `specs/roadmap.md`, changelog.
