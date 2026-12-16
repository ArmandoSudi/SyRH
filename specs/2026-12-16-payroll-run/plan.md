# Payroll run — plan

Task groups for roadmap phase 6.10, in this order **(asked)**:

1. the saved figures and the closing;
2. « Calcul » and « Périodes » on saved months;
3. the CNSS catch-up;
4. demo data, user guide and wrap-up.

Decision numbers (`D1`...) refer to [`requirements.md`](requirements.md). Each group ends with its tests
passing and is committed on its own.

## 1. Saved figures and closing

1. `BulletinPaie` and `LigneBulletin` (D6, D7), the saved answers (D9), their database checks (D8) and their
   migration. No update and no deletion (D10).
2. `apps/paie/bulletins.py`: the lines of a `Prestation`, then `enregistrer()` for a closing, in bulk, with
   its audit entry (D7, D11). The answers of « Calcul » move out of the view, so that the page and the saving
   share them.
3. `periodes.soumettre()` saves, and refuses while an agent is « À compléter » (D1, D2).
   `verifier_cloture()` refuses a closing without figures (D5).
4. The lock of the scales, in `baremes.enregistrer()`, and of the items (D12 to D14).
5. Tests: cases F1 to F8 of [`validation.md`](validation.md) first, then the refusals, the rejection, the locks,
   two submissions at once and the query count. The existing closing tests get agents that can be computed, or
   none.

## 2. « Calcul » and « Périodes »

1. `/api/paie/calcul/`: the saved answer for a month in the circuit or closed, the live one otherwise, and which
   of the two it is (D3, D4, D21).
2. `/api/paie/periodes/`: the four figures of a saved month (D23).
3. « Calcul »: the closed months in the list, the message, the month without figures. « Périodes »: the figures,
   the summary before submitting and the agents « À compléter » (D21 to D23).
4. Tests: a saved month read again exactly after its sources have changed, access for every profile, the
   screens.

## 3. CNSS catch-up

1. `apps/paie/rattrapage.py`: the pending months of each agent, read once for everyone, and those that fit (D15
   to D17, D19).
2. `prestation.py`: the lines, the total of deductions and the net pay (D18). The saved lines carry the month
   they catch up, and the database refuses the same month twice in one payslip.
3. « Calcul »: the part of the catch-up in « Retenues », its total, its lines in the detail, and what waits for
   the next pay.
4. Tests: cases K1 to K9, then a rejection, a month without figures and the query count.

## 4. Demo data, guide and wrap-up

1. Demo data: the two past months closed with their figures, an agent affiliated this month after a pending
   one, and the agent « À compléter » in the month in progress only. `create_demo_periodes` now needs the scales
   first: the order of the commands changes, in the README and the capture script too. Running them twice
   changes nothing.
2. User guide: simulation and saved figures, submitting, what is locked, the CNSS catch-up; screenshots.
3. `docs/questions-ouvertes.md`: the state of `Q51`.
4. `roadmap.md`: tick 6.10. `tech-stack.md`: `bulletins.py`, `rattrapage.py`, and which rows the later phases
   read.
5. Findings in `requirements.md`; `CHANGELOG.md` with the changelog skill before the merge.
6. Run every check of [`validation.md`](validation.md), the volume check included.
