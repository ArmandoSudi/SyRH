# End of dependant status — plan

Task groups for roadmap phase 2.14, in this order:

1. the record;
2. the event, the workflow and the dependants in force;
3. the API;
4. the screens;
5. demo data and the user guide;
6. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. **(asked)**

## 1. Backend: the record

1. `agents.FinDependance` (D1): fields, `module = "agents"`, `NO_DELETE`, ordering, `__str__`,
   the `operation` foreign key; database checks: exactly one dependant, a known cause, the cause
   allowed for the dependant (D2); unique end per wife and per child (D3).
2. `check_rules` (D2 to D4): the dependant of this agent and validated, the dates, the agent and
   the dependant fixed, frozen while submitted.
3. Remarriage (D10): drop the "one wife per agent" constraint; `Conjoint.check_rules` refuses a
   new wife while an earlier one has no validated end, or a marriage before that end.
4. Migrations; admin page (read and correct only) and the end shown on the wife and child inlines.
5. Tests:
   - creation for a wife and for a child, label, audit;
   - each refused cause; a second end; a draft dependant; another agent's dependant;
   - each date rule; never deleted;
   - remarriage refused, then allowed after a validated end and only after its date.

## 2. Backend: event, workflow and dependants in force

1. `TypeOperation.FIN_DEPENDANCE` (D6); a data migration adds its approval rule, off (D7).
2. `FinDependance` in `MODELES_EVENEMENT`, `evenements_de()`, `prefetch_evenements()`, the pieces
   check's `lignes` and `DETAILS_EVENEMENT`.
3. The piece of the cause (D5): `etat_pieces()` makes it mandatory for the row.
4. `Agent.conjoint_a_charge(jour)` and `Agent.enfants_a_charge(jour)` (D8, D9), replacing
   `conjoint_valide()` and `enfants_valides()`.
5. Tests:
   - the event and its piece per cause; submission refused without it, accepted with it; frozen;
   - routed to the superior, no approval by default;
   - in force: before and after a validated end; an end under validation keeps the dependant; a
     child the day before and the day of its 25th birthday; no limit without the parameter;
   - query counts stay fixed.

## 3. Backend: API

1. `POST` and `PATCH /api/agents/<id>/fins-dependance/` (D12) on the dependant viewset.
2. The agent detail: `fin` on the wife and each child, `date_limite` on each child.
3. `GET /api/agents/echeances-enfants/?jours=` (D14).
4. Permissions in `roles.py` (D11).
5. Tests:
   - who may record and correct; others get `403`;
   - refusals answer `400` on their fields;
   - correcting refused once submitted, allowed after a rejection;
   - the detail carries the ends; the deadlines list: in range, order, ended or past children
     left out, readers only.

## 4. Frontend

1. Types and API calls; `fin` and `date_limite` on the dependants.
2. `FinDependanceDialog.vue`: the cause (only those allowed for the dependant) and the date.
3. The Dépendants card (D13) and the timeline label (D15).
4. The dashboard card **Enfants atteignant 25 ans** (D14).
5. Tests (Vitest):
   - **Fin de qualité** only on a validated dependant without an end, for those who may add;
   - ended and past-limit dependants shown apart, with the pending status;
   - the dialog offers the right causes, sends the fields, shows the errors;
   - the dashboard card with and without children, hidden without the permission.
6. Check the summary and the dashboard in the light and dark themes and at tablet width.

## 5. Demo data and user guide

1. Demo data: a divorced wife with her judgment, entered before the workflow; a child who reaches
   25 within 90 days.
2. `docs/user-guide.md`: "Mettre fin à la qualité de dépendant" (the causes and their pieces, the
   automatic end at 25 years, remarriage) and the dashboard card.
3. Screenshots through `docs/capture_screenshots.py` (light theme) on the scratch servers; rebuild
   `user-guide.html`.

## 6. Wrap-up

1. Record decisions changed during implementation under "Found during implementation" in
   `requirements.md`.
2. `tech-stack.md`: the dependants in force.
3. Tick **2.14** in `roadmap.md`; run `/changelog`; run the quality gates.
