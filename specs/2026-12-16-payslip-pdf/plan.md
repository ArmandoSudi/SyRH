# Payslip PDF — plan

Task groups for roadmap phase 6.11, in this order **(asked)**:

1. the header settings and the payslip page;
2. the API, for one agent and for the whole staff;
3. the screens;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its tests
passing and is committed on its own.

## 1. Header and page

1. Add `reportlab` with `uv`. Add the two font files and their licence next to
   `backend/apps/paie/gabarits/logo-arptc.jpg` (D15, D28).
2. `EnTeteBulletin`, the dated versions of the header, with its database checks and its lock (D16 to D18, D20).
3. The days of a month of pay on `CloturePaie`, saved at the submission; the migration fills the closings that have
   figures (D7).
4. `apps/paie/bulletin_pdf.py`: the page from plain values, the marks « PROVISOIRE » and « SPÉCIMEN », the rows that
   tighten (D4 to D6, D8 to D15).
5. `apps/paie/impression.py`: the plain values of the saved payslips of a month, and their header, in a fixed number
   of queries (D2, D17, D22, D27).
6. Tests: cases E1 to E8 of [`validation.md`](validation.md) first, read back from the text of the PDF; then the
   header versions, the long payslip and the characters. Look at the pages as pictures before going on.

## 2. API

1. `/api/paie/bulletins/` and `/api/paie/bulletins/<agent>/`: refusals, file names, answer headers (D1, D21 to
   D23, D25).
2. `/api/paie/en-tetes/`: list, add, correct, the logo and the specimen (D16 to D20, D26). The rights in
   `roles.py`.
3. Tests: every profile, the months without a payslip, a rejection, the wrong files, the query count.

## 3. Screens

1. « Calcul » and the detail of an agent: « Bulletin » and « Bulletins de paie » (D24).
2. « Périodes »: « Bulletins de paie » on a month with figures (D24).
3. « En-tête du bulletin »: the versions, the dialog with the address, the logo and « Aperçu », and why a version is
   locked (D16 to D19).
4. Tests of the screens, in both themes.

## 4. Demo data, guide and wrap-up

1. Demo data: a first header with an address that says it is an example. Running the command twice changes
   nothing.
2. User guide: printing one or all, provisional and official, the header; screenshots with a sample payslip.
3. `docs/questions-ouvertes.md`: `Q58` and `Q59`. `docs/matrice-roles.md`: who prints and who keeps the header.
4. `tech-stack.md`: ReportLab in the overview, the two new modules, and PDF generation removed from the decisions
   not yet taken. `roadmap.md`: tick 6.11.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md), the volume check included.
