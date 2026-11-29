# Data import — validation

How to know phase 2.15 is done and `feature/data-import` can be merged. All parts must pass:
quality gates, automated tests for every acceptance criterion, the walkthrough, the checks and the
user guide. **(asked)**

Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six, from [`tech-stack.md`](../tech-stack.md), green on the branch tip:

| Check | Command |
| --- | --- |
| Backend tests | `cd backend && uv run python manage.py test` |
| Backend lint and format | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| No missing migration | `cd backend && uv run python manage.py makemigrations --check` |
| Frontend tests | `cd frontend && npx vitest run` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend type-check and build | `cd frontend && npm run build` |

## 2. Acceptance criteria

Each criterion is covered by at least one automated test, run against PostgreSQL.

### Template and reading

| # | Criterion | Decision |
| --- | --- | --- |
| T1 | The template has the six sheets with their headers, an ignored example row and the Codes sheet of the open reference data. | D1 to D3 |
| T2 | Dates as Excel dates or `JJ/MM/AAAA`, codes and sexe in any case with spaces, are read; empty rows are skipped. | D4 |
| T3 | A file that is not `.xlsx`, misses a sheet or a column, exceeds 5 MB or 5 000 rows is refused with a French message. | D10 |

### Checks, dry run and import

| # | Criterion | Decision |
| --- | --- | --- |
| C1 | A matricule already in SyRH, twice in the file, or unknown in another sheet is an error on its row. | D5 |
| C2 | Each row breaking its model's rules is reported on its sheet, row and column with the model's French message; an unknown code on its column. | D6 |
| C3 | The dry run saves nothing and gives the counts or every error. | D7 |
| C4 | The import saves everything when there is no error, nothing otherwise. | D8 |
| C5 | Imported rows count as validated: the agents are active with their seniority, their dependants in force; each row is audited with the importing user. | D9 |
| C6 | The next matricule suggested follows the imported `AR/` matricules. | D11 |
| C7 | 500 agents with their history are checked and imported in a number of queries that grows linearly, within one minute. | D10 |

### Journal, API and screen

| # | Criterion | Decision |
| --- | --- | --- |
| V1 | Each import is journaled with its file name, hash, author, date and counts; the same file is refused twice. | D14 |
| V2 | Only the Direction RH downloads the template, checks and imports; others get `403`. | D12, D15 |
| V3 | **Importer** is offered only after a dry run without error on the same file. | D13 |
| V4 | The page shows the counts, or the errors in a table by sheet, row and column, and the past imports. | D13 |

## 3. Walkthrough

On the scratch database (`backend-scratch` and `frontend-scratch`) with the demo data.

1. Sign in as `demo.direction`: **Agents → Import des dossiers**; download the template, open it:
   six sheets, an example row, the Codes sheet.
2. Upload the demo file with errors, **Vérifier**: the error table lists each error with its
   sheet, row and column; **Importer** stays unavailable.
3. Upload the clean demo file, **Vérifier**: the counts; **Importer**: the journal shows the
   import; the new agents are in the list, active, with their history and dependants on their
   summary.
4. Upload the same file again: refused, already imported.
5. Generate a 500-agent file with history and import it on a fresh scratch copy: done within a
   minute.
6. As `demo.carriere`: no **Import des dossiers**; the API answers `403`.

Also check: French text with correct accents everywhere.

## 4. Checks

- **Light and dark themes, tablet width (768 px)**: the page with errors, with the counts, with
  the history.
- **Excel**: the template opens in Excel and LibreOffice without warning.

## 5. User guide

- `docs/user-guide.md` has "Importer les dossiers existants", with light-theme screenshots taken
  by `docs/capture_screenshots.py`; `user-guide.html` is rebuilt.

## 6. Definition of done

- [x] Parts 1 to 5 pass.
- [x] Nothing listed as out of scope slipped in: no update of existing agents, no pieces, no bank
      accounts, no CSV.
- [x] Any decision changed during implementation is recorded under "Found during
      implementation" in `requirements.md`.
- [x] `tech-stack.md` lists `openpyxl` and the import package.
- [x] **2.15 Data import** is ticked in `roadmap.md`.
- [x] `/changelog` has been run on the branch.
- [x] The branch is one reviewable change, per the roadmap's working rules.
