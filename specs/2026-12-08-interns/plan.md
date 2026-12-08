# Interns — plan

Task groups for roadmap phase 5.8, in this order **(asked)**:

1. the register and its validation;
2. the pages and documents;
3. the alert and the certificate;
4. the allowances and hiring;
5. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The register and its validation

1. `TypeStage` in `referentiels`, dated, with its API, roles and « Types de stage » tab; a schema
   migration, then the seed (D3).
2. A new app, `stagiaires`: `Stagiaire`, `Stage` and `ChangementStage`, audited, never deleted, with
   their checks (D1, D2, D4, D6 to D8).
3. `TypeOperation.STAGE` and `CHANGEMENT_STAGE`, about no agent, and their rules, off; « Validations »
   shows the intern in the agent's place (D5, D6).
4. The API and the roles (D5 to D9, D19).
5. Tests (validation A1, A4).

## 2. The pages and documents

1. `DocumentStagiaire`, on the same checks and encrypted storage as `Document`, and its API (D11).
2. `features/stagiaires`: the list, the entry dialog with its duplicate check, the intern's page with
   its changes, cancellation and documents (D4, D9 to D11); the menu entry.
3. Specs for the pages and « Validations ».

## 3. The alert and the certificate

1. `Alerte` may be about an intern instead of an agent, in the engine, the API, the daily email and
   the « Alertes » page; the « Fin de stage » calculator and its seeded type (D12).
2. The certificate's number and issue, and its A4 page (D13, D14).
3. Tests (validation A2) and specs.

## 4. The allowances and hiring

1. « Primes du mois »: the count, the API, the page and the Excel file (D15, D16).
2. `engager()` accepts an intern: prefill, checks and link, in one transaction (D17, D18).
3. Tests (validation A3) and specs.

## 5. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_stagiaires`: internships in progress, ending soon, finished with a certificate, and
   awaiting validation; one with an allowance, one extended. Added to the demo loop in
   `docs/deployment.md`; a demo test.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.8 in `specs/roadmap.md`, changelog.
