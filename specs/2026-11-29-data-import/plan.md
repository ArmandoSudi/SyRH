# Data import — plan

Task groups for roadmap phase 2.15, in this order:

1. the template and the reader;
2. the checks and the dry run;
3. saving and the journal;
4. the API;
5. the screen;
6. demo file and the user guide;
7. wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its
tests passing and is committed on its own. **(asked)**

## 1. Backend: template and reader

1. Add `openpyxl` (D16) with `uv add`; note it in `tech-stack.md`.
2. `apps/agents/importation/modele.py`: build the template (D1 to D3) with the Codes sheet from the
   reference data open today.
3. `apps/agents/importation/lecture.py`: read a workbook into rows per sheet, with their Excel row
   numbers; dates, codes and sexe as D4; skip the example and empty rows; refuse a missing sheet
   or column, a file over 5 MB or 5 000 rows (D10), a file that is not `.xlsx`.
4. Tests:
   - the template has its sheets, headers, example and codes;
   - reading the template back gives no row;
   - dates in both forms, codes with spaces and case, empty rows;
   - each refused file.

## 2. Backend: checks and dry run

1. `apps/agents/importation/import_.py`: `importer(fichier, auteur, verifier=True)` runs every row
   through its model in the order of D6, inside a transaction; collects the errors (sheet, row,
   column, message); rolls back when `verifier` or when there is any error (D7, D8).
2. Codes to rows: contract type, unit, function, grade and échelon open on the row's date; an
   unknown code is an error on its column.
3. Matricules (D5): already in SyRH, twice in the file, unknown in another sheet.
4. Tests:
   - a clean file: the counts, nothing saved after the dry run;
   - each kind of error on its sheet, row and column, with the model's French message;
   - a row of an agent refused is reported once;
   - errors in several sheets at once;
   - a file of 500 agents with their history runs in a reasonable time and a fixed number of
     queries per row.

## 3. Backend: saving and the journal

1. Import (D8, D9): commit when there is no error; rows without operation, author stamped.
2. `agents.ImportDossiers` (D14) with its migration and admin page (read only); the same file is
   refused twice.
3. The matricule suggestion after an import (D11).
4. Tests:
   - everything saved and audited with its author; the agents are active with their seniority,
     their dependants in force;
   - nothing saved when there is an error;
   - the journal row and the refusal of the same file;
   - the next matricule.

## 4. Backend: API

1. The four endpoints of D15 and the permission of D12 in `roles.py`.
2. Tests:
   - the template downloads as `.xlsx`;
   - dry run and import answer the counts or the errors;
   - others than the Direction RH get `403`;
   - the history.

## 5. Frontend

1. `features/agents/api/importation.ts`; route `/agents/import`, `meta` permission
   `agents.importer_dossiers`; a link from the agent list for those who have it.
2. `ImportDossiersView.vue` (D13): template download, file choice, **Vérifier**, the counts or
   the error table, **Importer** after a clean dry run of the same file, the past imports.
3. Tests (Vitest):
   - the page hidden without the permission;
   - **Importer** disabled until a clean dry run, and again after choosing another file;
   - the error table; the counts; the history.
4. Check the page in the light and dark themes and at tablet width.

## 6. Demo file and user guide

1. `docs/demo/import-dossiers.xlsx`: a few agents with history and dependants, and a copy with
   errors, built by a script so they stay in step with the demo reference data.
2. `docs/user-guide.md`: "Importer les dossiers existants" (the template, the dry run, the
   import, the journal).
3. Screenshots through `docs/capture_screenshots.py` (light theme) on the scratch servers; rebuild
   `user-guide.html`.

## 7. Wrap-up

1. Record decisions changed during implementation under "Found during implementation" in
   `requirements.md`.
2. `tech-stack.md`: `openpyxl`, the import package.
3. Tick **2.15** in `roadmap.md`; run `/changelog`; run the quality gates.
