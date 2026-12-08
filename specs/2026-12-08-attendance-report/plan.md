# Monthly attendance report — plan

Task groups for roadmap phase 5.7, in this order **(asked)**:

1. the setting and the count;
2. the page;
3. Excel and print;
4. demo data, user guide, walkthrough and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The setting and the count

1. `TypeAbsence.compte_absenteisme`, out of `REGLES_FIXES`; a schema migration, then a data
   migration for the starting values (D6, D7). The field on the « Absences » tab, its form and the
   admin.
2. `agents/presences.py`: the days of a month per agent, unit and type, computed in a fixed number of
   queries, then grouped by agent and by unit (D1 to D6, D9 to D11).
3. `GET /api/agents/presences/?mois=&unite=`, for `access_personnel` (D5, D8, D16).
4. Tests (validation A1 to A3).

## 2. The page

1. `PresencesView.vue` at the address of the « Présences » entry: month, service, summary and the two
   views (D12, D13), the note on Saturdays (D1) and the absences awaiting validation (D8).
2. Specs for the page and the « Absences » tab.

## 3. Excel and print

1. `GET /api/agents/presences/export/`: the same figures in two sheets (D14); test (validation A4).
2. The print layout, A4 landscape (D15).

## 4. Demo data, user guide, walkthrough and wrap-up

1. Check that the existing demo absences give a telling report; add to them only if needed.
2. User guide with screenshots; rebuild `user-guide.html`.
3. The walkthrough of [`validation.md`](validation.md) on the scratch servers.
4. Findings in `requirements.md`, tick 5.7 in `specs/roadmap.md`, changelog.
