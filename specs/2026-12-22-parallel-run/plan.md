# Parallel run — plan

Four groups, one commit each. **(asked)** Decision numbers refer to [`requirements.md`](requirements.md).

## 1. The run and the official figures

1. The run: first month, switch, one at most; which months belong to it, asked in one place (D1, D2, D19).
2. The official figures of a month: one import in force, its agents, their amounts per item, the « Autres » (D6, D9).
3. The Excel template and its reading, with the errors by cell (D6 to D8).
4. No transfer order and no email for a month of the run; the mark on its payslips, the notice on its returns (D4, D5).
5. API: read, start and cancel the run; template and import of a month; permissions (D22, D23).

## 2. The comparison, the explanations and the switch

1. The comparison, from the live calculation or the saved payslips (D10 to D12).
2. The explanations, one or several agents, and when they lapse (D14 to D16).
3. The report in PDF and Excel (D13).
4. The switch in the validation circuit, its conditions and its locks (D17 to D19).
5. The adjustments of the months of the run, named but not paid after the switch (D20, D21).

## 3. The screens in Paie

1. « Paie › Double paie »: start, the months with their state, the import with its errors, what the switch waits for.
2. The comparison of a month: totals, filters, agents, explanations one by one or together, files.
3. « Périodes », « Virements », « Calcul » and « Validations »: the mark of the run, the notices, the switch to approve.
4. Who sees what (D22).

## 4. Demo data, guide and wrap-up

1. Demo: a run with official figures that differ by a rounding, a rule, an agent missing on one side; a command that
   writes a filled template to try the import. Kept apart from the other demo commands, whose months are paid by SyRH.
   Run twice, it changes nothing.
2. User guide with screenshots, `Q67`, role matrix, `docs/deployment.md` (the switch), `tech-stack.md`, roadmap.
3. Every check of [`validation.md`](validation.md), the findings, the changelog.
