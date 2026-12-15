# Pay scales — plan

Task groups for roadmap phase 6.2, in this order **(asked)**:

1. the models, the migration and the lookup;
2. the API, the admin and the roles;
3. the « Paie › Barèmes » tab;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own.

## 1. Models, migration and lookup

1. `RubriquePaie.genre_bareme`: the kind of scale an item takes, or none (D2).
2. `Bareme` (item, effective date, rate, the two family amounts), `MontantGrade` (version, grade,
   amount) and `TrancheIPR` (version, upper bound, rate), audited, never deleted (D1, D3 to D7).
   Database checks for what they can hold (one version per item and date, one line per grade,
   amounts and rates in range); the rest in a service that saves a version and its lines at once,
   checking its kind, the grades open on its date and the brackets, French messages on their
   field.
3. `valeur_au()` (D8).
4. The data migration of D9.
5. Tests (`paie/test_baremes.py`).

## 2. API, admin and roles

1. `/api/paie/baremes/`: list by item, with their lines; create and correct a version with its
   lines in one request (D10). The items list gains `genre_bareme` and the version in force.
2. Permissions: `HasModuleAccess("paie")` to read, the model permissions to write (D11), given to
   Rémunération and its chef in `accounts/roles.py`.
3. Admin pages, read-only for the lines' parent, never deleting.
4. Tests: access by profile, the fields and errors, the audit.

## 3. The tab

1. `features/paie`: the API client, the « Barèmes » tab after « Rubriques ».
2. The list of items with their version in force; an item's versions and values; the version
   dialog with its grid by kind (grades open on the date, a rate, bracket lines to add and
   remove, the two amounts), prefilled from the version in force; server messages under their
   field or line.
3. Tests: the list, each kind of grid, prefilling, the errors, the buttons by permission.

## 4. Demo data, guide and wrap-up

1. `create_demo_baremes`: an amount per demo grade for each item that takes one, and the example
   IPR brackets of the fixed rules (0–400 USD: 10 %, 401–800 USD: 12 %, then one more).
2. User guide: a « Barèmes » part in the Pay section, with screenshots.
3. `roadmap.md`: tick 6.2. `tech-stack.md`: the scales and `valeur_au()`.
4. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
5. Run every check of [`validation.md`](validation.md).
