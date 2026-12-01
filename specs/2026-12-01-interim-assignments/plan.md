# Interim assignments — plan

Task groups for roadmap phase 3.3, in this order:

1. the record;
2. the event, the workflow and the API;
3. the circuit hand-over;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. Reuse the 3.1 and 3.2 code where it fits rather than
copying it: the decision check of `ChangementCarriere`, the holder lookup of
`Affectation.titulaire()`, the career viewset and dialog patterns.

## 1. Backend: the record

1. `agents.Interim` (D1): fields, `module = "agents"`, `default_permissions = NO_DELETE`, the
   both-or-neither decision check, `date_fin >= date_debut` check, the two exclusion constraints
   on `daterange(date_debut, date_fin, '[]')` (per unit and function, per agent) (D5, D6);
   migration.
2. Factor the holder lookup out of `Affectation.titulaire()` into a function taking unit,
   function and day, used by both; `Interim` computes `titulaire_remplace` from it (D3).
3. `Interim.check_rules`, from `clean()` and `save()`: level ≥ 2 and open on the start (D2), not
   one's own post (D4), dates and contract (D5), overlap messages naming the other interim (D6),
   decision required under `circuit` (D7, through the shared decision check).
4. `Interim.objects.en_vigueur(jour)` (D10).
5. `TypeOperation.INTERIM` (needed by the decision rule of a saved row).
6. Tests (`test_interims.py`): each D2 to D7 rule, vacant post accepted, replaced holder computed
   and recomputed on correction, database constraints, rows outside the workflow unchecked,
   `en_vigueur` bounds (start and end day inclusive, validated only), audit with author; the 3.2
   holder tests still pass after the refactor.

## 2. Event, workflow and API

1. Data migration adding the `RegleApprobation` of Intérim, off (D8).
2. Opening the Intérim operation on create; the pieces check refuses submission without the
   Décision; no approval step.
3. `Interim` joins `MODELES_EVENEMENT`, `evenements_de()` and `DETAILS_EVENEMENT` (D9).
4. Admin: an "Intérims" inline on the agent, the form setting `circuit` on new rows,
   `titulaire_remplace` read-only, a new row opening its operation (moved from group 1: it needs
   the operation opening).
5. `agents.add_interim` / `agents.change_interim` for Gestion de carrière in `roles.py` (D13).
6. `/api/agents/<id>/interims/` in `carriere_views.py`: list (as holder and as replaced holder,
   with a `role` field), create, partial update while draft or rejected (D13, D14);
   `titulaire_remplace` read-only.
7. Tests: workflow (submit, validate, author refused), API per-field errors, a submitted row
   cannot be changed, access (Gestion de carrière writes, readers read, 403 on writes for others,
   401 anonymous), audit, timeline details.

## 3. The circuit hand-over

1. `circuit._titulaires(unite, jour)`: add validated interims in force in that unit as holders of
   their function's level, drop the replaced holder for that day (D11).
2. Tests: an entry waiting for a chef de bureau goes to the interim holder on the start date and
   back the day after the end; a pending (not validated) interim changes nothing; an interim of a
   vacant post fills it; an interim directeur approves; the interim holder as author skips to the
   next level (D12); their own entries still go to their own superior.

## 4. Screens

1. `api/interims.ts`; the Carrière card gets an "Intérims" list and a "Nouvel intérim" button
   (D14); `InterimDialog.vue` with the unit tree, the functions of level ≥ 2 open on the start,
   the dates, the decision and the replaced holder shown read-only; correction of a draft or
   rejected row; general refusals through `messagesHorsChamps()`.
2. The summary's current position shows the interim in force (D15); the timeline details.
3. Vitest tests: list rows, roles ("Remplacé par"), "en cours" tag, permission gating, dialog
   filters (level ≥ 2 only) and server errors under their fields.
4. Check light and dark themes and phone width.

## 5. Demo data and user guide

1. `create_demo_agents`: one validated interim in force (an agent holding a chef de service post
   while its holder is away); one interim entered by `demo.carriere` and submitted, waiting for
   `demo.chef-bureau-carriere`; one interim that hands over the validations of
   `demo.chef-bureau-carriere` for the walkthrough's circuit step.
2. User guide: "Record an interim (Nouvel intérim)" and "Who validates during an interim", with
   screenshots; rebuild `user-guide.html`.

## 6. Wrap-up

1. Tick 3.3 in [`roadmap.md`](../roadmap.md); update [`tech-stack.md`](../tech-stack.md)
   (the `Interim` model, the circuit reading interims).
2. Record findings in `requirements.md`.
3. Run the changelog skill. Merging into `main` stays the user's call.
