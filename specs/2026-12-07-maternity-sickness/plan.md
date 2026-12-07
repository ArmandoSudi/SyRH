# Maternity and sickness — plan

Task groups for roadmap phase 5.4, in this order **(asked)**:

1. the nature of the types and the maternity rules;
2. the sick leave cumul and the Direction RH's approval;
3. the absence dialog and the fiche;
4. the monthly list for pay;
5. the three alerts;
6. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The nature of the types and the maternity rules

1. `TypeAbsence.nature` with its constraints and its place in `REGLES_FIXES` (D1); the data
   migration for `MAL` and `MAT` (D2); serializer and the « Absences » tab of Référentiels.
2. `Absence.naissance_prevue` and `Absence.naissance` (D5); female agents only (D3); the last
   day computed before the other checks, for a new leave and a corrected draft (D4).
3. `absences.enregistrer_naissance()` and its endpoint for a validated leave (D5).
4. `view_naissance_absence` in the roles; the serializer leaves the dates out without it (D6).
5. Tests (validation A1, and A4 for the birth dates).

## 2. The sick leave cumul and the Direction RH's approval

1. `agents.maladies` module: `cumul(agent, jour, exclure)`, `limite(type, debut)`, and
   `apercu(agent, type, debut, fin, exclure)` with the days, cumul, limit and days beyond
   (D7, D8).
2. `approbation_maladie`, registered in `services.approbations` next to the leave hook (D9).
3. `GET /api/agents/<id>/absences/apercu-maladie/?type=&debut=&fin=&exclure=` (D10), and the
   cumul today for the fiche (D19).
4. Tests (validation A2).

## 3. The absence dialog and the fiche

1. `AbsenceDialog.vue` for both natures (D18), reusing the preview pattern of annual leave.
2. `AbsencesCard.vue`: the cumul, the birth dates and « Date de naissance » (D19).
3. Specs for the dialog and the card.

## 4. The monthly list for pay

1. `GET /api/agents/absences/paie/?mois=&unite=` (D11, D12), reusing the month and unit
   parameters of the planning; `view_absences_paie` in the roles (D13).
2. `MaladieMaterniteView.vue`, its route and menu entry (D20).
3. Tests for the endpoint (validation A3, A4) and a spec for the page.

Written so that phase 5.5 can add the other types to the same endpoint.

## 5. The three alerts

1. `Cle.MALADIES_REPETEES` with its bounds and default value (D16).
2. The three calculators in `agents/alertes.py` and the migration for their `TypeAlerte` rows
   (D14 to D17).
3. Tests (validation A5).

## 6. Demo data, user guide, walkthrough and wrap-up

1. `create_demo_maladies`: a validated maternity leave near its end, an agent close to six
   months of sick leave, one past it awaiting the Direction RH, and one with three separate
   leaves; added to the demo loop in `docs/deployment.md`; a demo test. Existing demo maternity
   leave, if any, follows D4.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.4 in `specs/roadmap.md`, changelog.
