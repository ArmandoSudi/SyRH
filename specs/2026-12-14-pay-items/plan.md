# Pay items — plan

Task groups for roadmap phase 6.1, in this order **(asked)**:

1. the model and the migration with the initial list;
2. the API, the admin and the roles;
3. the « Paie › Rubriques » page;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. The model and the initial list

1. A new app `paie`, registered in the settings, its `module = "paie"` for the audit log (D1).
2. `RubriquePaie` with its choices `NatureRubrique`, `ModeCalcul`, `BaseCalcul`, `RoleRubrique`
   (D2 to D7), on the base model and the dated-list rules of `referentiels` (code in capitals,
   unique over overlapping periods, closing after opening); the checks of D4 and D5 in `clean()`
   and as database constraints, French messages on their field; the fixed rules of D8 through
   `RegleFixeMixin`, with no relation yet.
3. Migrations: the schema, then the data migration of D9 (creates missing codes only).
4. Tests (`paie/tests.py`): each rule in the model and the database, the one-open-item-per-role
   check across periods, the initial list, the migration run twice, audit entries.

## 2. API, admin and roles

1. `/api/paie/rubriques/`: list open on a date, `toutes`, by nature; create, correct, successor at
   a date and close through the edition mixin of `referentiels` (D10).
2. Permissions: `HasModuleAccess("paie")` to read; the model permissions to write (D11);
   `accounts/roles.py` gives view/add/change to Rémunération and its chef; `sync_groups` runs.
3. The admin page, never deleting.
4. Tests: access by profile, the API fields and errors, the successor keeping the flags.

## 3. The page

1. `features/paie`: the API client, the route `/paie` replacing the placeholder, the menu entry.
2. The list with its filters and tags; add, correct, replace and close with the edit dialog of
   `features/referentiels` (a new `Edition` entry, its API path made configurable if needed); the
   fields shown or hidden by mode (base, role).
3. Tests: the list, the filters, the dialog fields by mode, the server messages under their field,
   the buttons by permission.

## 4. Demo data, guide and wrap-up

1. Nothing to add to the demo data: the migration creates the items; the demo accounts already hold
   the roles. Check `create_demo_users` gives Rémunération its new permissions.
2. User guide: a « Paie › Rubriques » section, with a screenshot.
3. `roadmap.md`: tick 6.1. `tech-stack.md`: the `paie` app and `RubriquePaie`.
4. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
5. Run every check of [`validation.md`](validation.md).
