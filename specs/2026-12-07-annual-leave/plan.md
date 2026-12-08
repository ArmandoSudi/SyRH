# Annual leave — plan

Task groups for roadmap phase 5.3, in this order **(asked)**:

1. holidays and parameters;
2. the entitlement and balance calculation, and the opening balance;
3. leave beyond the balance through the Direction RH's approval;
4. the « Congé annuel » card on the fiche and the balance in the absence dialog;
5. the « Planning des congés » page;
6. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the dated reference pattern (`Banque`,
`TypeAbsence`: model, serializer, tab), the general parameters, `anciennete_au()`, the agent
event pattern for the opening balance (`Absence`: operation, circuit, fiche section), and the
unit tree filter of the « Absences » page.

## 1. Holidays and parameters

1. `referentiels.JourFerie` (D1): name, day, month, optional year, opening and closing dates;
   day and month valid together (29 February only with a year that has it); no two open
   holidays on the same date; `feries(debut, fin)` returning the holiday dates of a period.
2. Data migration seeding the DRC holidays from 01/01/2015 (D2).
3. `Cle.JOURS_CONGE_MOIS` and `Cle.ANCIENNETE_CONGE` with their units and bounds, and a data
   migration opening their default values (D5, D6).
4. API and the « Jours fériés » tab, edited by the reference editors; the two parameters on the
   « Paramètres » tab.
5. Tests (validation A2 for the holidays).

## 2. The entitlement and balance calculation, and the opening balance

1. `agents.conges` module: `jours_ouvres(debut, fin)` (D3), `jours_pris(agent, annee)` from
   absences counting against leave, validated or awaiting validation, split by year (D3, D4),
   `droit(agent, annee, jour)` with the months of service and the seniority bonus (D5 to D7),
   `solde(agent, jour)` with the carry-over, its expiry, the days lost and the negative carry
   (D8, D9), returning every term.
2. `agents.SoldeConge` (D10): agent, year, days (one decimal), reason, operation; one per agent;
   `TypeOperation.SOLDE_CONGE` without Direction RH approval; no piece, so not in
   `MODELES_EVENEMENT`; never deleted; admin read only.
3. Permissions for Administration du personnel and its chef (D13).
4. API: `GET /api/agents/<id>/conges/?annee=` (the terms of D9 and the year's leave with their
   working days), the opening balance (create, correct a draft, submit through the existing
   validation endpoints).
5. Tests (validation A1, A2, A3, A5).

## 3. Leave beyond the balance through the Direction RH's approval

1. An `approbations` hook in `validations.services`, next to `verifications`: functions that
   answer whether an operation needs the Direction RH whatever its rule; `soumettre` stores
   `approbation_requise = rule or any hook` (D11).
2. The leave hook: an absence counting against leave whose working days exceed the balance on
   its first day, the others counted (D11); its reason « Au-delà du solde : N jours » on the
   operation's lines in the Validations page.
3. `solde_apres` in the absence API for the dialog (D12).
4. Tests (validation A4).

## 4. The « Congé annuel » card and the dialog

1. `api/conges.ts`: the balance, the opening balance calls.
2. `CongeAnnuelCard.vue` on the fiche (D14): the year picker, the terms, the year's leave, the
   « Solde initial » dialog and its circuit buttons, the warning of D12 on a leave awaiting
   submission.
3. The absence dialog (D15): working days and balance after for a type counting against leave,
   the warning.
4. Specs for the card and the dialog.

## 5. The « Planning des congés » page

1. `GET /api/agents/conges/planning/?unite=&mois=` (D16): the agents in service in the unit and
   its sub-units during the month, their leave of the month (dates, status), the month's
   holidays.
2. `PlanningCongesView.vue`: the unit tree, the month with previous and next, the grid with
   weekends and holidays shaded, validated filled and pending hatched, a legend, rows linking to
   the fiche; scrolls sideways on a phone. Route and menu entry.
3. Tests for the endpoint and a spec for the page.

## 6. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_conges`: opening balances for the agents in service (one beyond its balance),
   leave validated, awaiting validation and beyond the balance; added to the demo loop in
   `docs/deployment.md`; a demo test.
2. User guide: the « Jours fériés » tab, the two parameters, the « Congé annuel » card, the
   balance in the dialog, leave beyond the balance, the planning page, with screenshots;
   rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.3 in `specs/roadmap.md`, changelog.
