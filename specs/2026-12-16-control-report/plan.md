# Control report — plan

Task groups for roadmap phase 6.12, in this order **(asked)**:

1. the comparison and the causes;
2. the justifications, the blocked closing, the API and the files;
3. the screens;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its tests
passing and is committed on its own.

## 1. Comparison and causes

1. `bulletins.py`: build the payslips of a month without saving them, for the closing and for the comparison (D3).
2. `apps/paie/ecarts.py`: an agent's month in a form that can be compared; the differences; the causes (D3 to D8).
3. `apps/paie/evenements.py`: the dated events, and those recorded since a closing (D8, D9).
4. `apps/paie/controle.py`: the report of two months, with its entries, exits and totals (D1, D2, D5, D9 to D11).
5. Tests: cases E1 to E15 of [`validation.md`](validation.md) first.

## 2. Justifications, closing, API and files

1. `JustificationEcart` and `CloturePaie.controle`, with their migration (D11 to D13, D15).
2. `periodes.soumettre()` refuses unjustified anomalies and saves the report (D14, D15).
3. `/api/paie/controle/`, its justifications and its files; the rights in `roles.py` (D12, D16 to D18).
4. The PDF and the Excel file (D18).
5. Tests: every profile, a rejection, a stale justification, the filters, the query count.

## 3. Screens

1. « État de contrôle », a tab of Paie: totals, entries, exits, filters, the agents and their items (D4 to D8, D17).
2. The justification of an anomaly (D12, D13).
3. « Périodes »: the anomalies before the submission, and the link to the report (D14, D15).
4. Tests of the screens, in both themes.

## 4. Demo data, guide and wrap-up

1. Demo data: an anomaly in the month in progress. Running the command twice changes nothing.
2. User guide with screenshots; `Q60`; `docs/matrice-roles.md`; `tech-stack.md`; `roadmap.md`.
3. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
4. Run every check of [`validation.md`](validation.md), the volume check included.
