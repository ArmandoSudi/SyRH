# Pay items — requirements

Roadmap phase **6.1 Pay items**: the list of everything that can appear on a payslip (gains,
deductions, employer contributions, statutory benefits), each with how SyRH computes it, set
without development (`REM-01`, `REM-30`, `Q10`). First phase of Milestone 6 (Rémunération): the
scales of 6.2 give the amounts and rates, the phases 6.4 to 6.10 compute the items.

Branch: `feature/pay-items`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `REM-01`: set the pay items without development: label, nature (gain, deduction,
    contribution), base, formula, taxable and contributable.
  - `REM-30`: the payslip shows only the items that are not zero, in an order that can be set.
  - Section 7.6, the payslip model: bilingual French / English, in USD; gains (base salary, then
    seniority bonus, then the others), gross total, deductions (CNSS employee share, taxable base,
    IPR, union dues, others), statutory benefits (housing and transport), net pay.
- **`docs/questions-ouvertes.md`**: `Q10`, the items include interim, overtime, family allowances,
  loans and advances; HR adds or removes items in the system.
- **`missions.md`**, fixed business rules (2026-12-14): pay (prestation) = base salary +
  transport; IPR on the base salary only, by brackets; union dues 2 % and CNSS 5 % of the base
  salary, the employer share on top; family allowances per child and per wife; school bonus by
  grade; internal and bank loans deducted from pay. Principles 1 (the database is the product),
  6 (rules are parameters, not code), 7 (traceable), 8 (nothing is physically deleted), 9 (least
  privilege: pay is read by Rémunération and HR management only).
- **Already in place**: the dated reference lists of Milestone 1 (opening and closing dates, a
  successor at a date, never deleted, audited) and their generic edit dialog; the `paie` module
  permission, opened by Rémunération, its chef and the Direction RH; a placeholder « Paie » page;
  `Cle.JOURS_BASE_PAIE` (26), `TypeAbsence.effet_paie`, `MajorationHeures`, `TypeSanction.retenue`,
  which later phases turn into items.

## Scope

### In scope **(asked)**

1. **The pay item**: a dated reference row, with its labels, nature, flags, order and calculation
   mode.
2. **The initial list** of the ARPTC's items, created by a data migration.
3. **The API, the admin and the roles.**
4. **The « Paie › Rubriques » page**, with its edit dialog.
5. **Demo data, user guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Amounts and rates (scales by grade, CNSS and union rates, IPR brackets) | Phase 6.2 |
| Computing any item | Phases 6.4 to 6.10 |
| A formula typed by Rémunération | Not built **(asked)**: fixed calculation modes instead |
| Payslip layout and printing | Phase 6.11 |
| Periodic bonuses (13th month, year-end bonus, `REM-07`) | Added as items by Rémunération once 6.2 gives their amounts |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-14.

### The item

- **D1 — A new app, `paie`.** `paie.RubriquePaie`, audited under the `paie` module, never deleted,
  with opening and closing dates and a successor at a date, like the reference lists.
- **D2 — Fields.** `code` (unique over overlapping periods, in capitals), `libelle` (French),
  `libelle_en` (English, required: the payslip is bilingual), `nature`, `mode_calcul`, `role`,
  `base`, `imposable`, `cotisable`, `ordre`, `date_ouverture`, `date_fermeture`.
- **D3 — Nature.** « Gain », « Retenue », « Cotisation patronale » (paid by ARPTC, not on the net),
  « Avantage légal » (housing and transport, shown apart on the payslip, added to the net).
- **D4 — Calculation mode (asked).** One of:
  - « Barème par grade »: an amount per grade, from the scales of 6.2;
  - « Taux × base »: a rate from 6.2 times a `base`, « Salaire de base » or « Total brut »;
  - « Quantité × taux »: days or hours times a rate (overtime bands, interim days);
  - « Montant saisi »: an amount entered for the month (an advance, a one-off bonus);
  - « Calculé par SyRH »: computed by a later phase from its `role`.
  `base` is required for « Taux × base » and empty otherwise; `role` is required for « Calculé par
  SyRH » and empty otherwise. Checked by the model and the database, French messages on the field.
- **D5 — Roles.** A fixed list the pay engine reads: salaire de base, prime d'ancienneté,
  allocations familiales, prime de scolarité, prime d'intérim, heures supplémentaires, retenue
  pour absence, CNSS, IPR, remboursement de prêt, retenue pour prêt bancaire. At most one open item
  per role on any day (database check), so the engine finds one item. Other items carry no role:
  no code depends on an item's code.
- **D6 — Taxable and contributable.** `imposable` puts the item in the IPR base, `cotisable` in the
  CNSS base. In the initial list only the base salary is both, as the fixed rules say (IPR and CNSS
  on the base salary only); Rémunération can change them for a new item.
- **D7 — Order.** `ordre`, a positive number, sorts the items within their nature on the payslip
  (`REM-30`); two items may share it, then the code decides.
- **D8 — A used item keeps its rules.** Nature, mode, role and base are corrected in place until a
  payroll uses the item; after that they change only through a successor (the « fixed rules » of
  the reference lists). Labels, flags and order are corrected in place. Until 6.10 no payroll
  exists, so everything is still correctable.

### The initial list

- **D9 — A data migration (asked)** creates the ARPTC's items, opened on 1 January 2015, so that
  every environment has the items the payslip model names:

  | Code | Libellé | Nature | Mode | Rôle or base |
  | --- | --- | --- | --- | --- |
  | SAL-BASE | Salaire de base | Gain | Calculé | salaire de base (imposable, cotisable) |
  | ANC | Prime d'ancienneté | Gain | Calculé | prime d'ancienneté |
  | INT | Prime d'intérim | Gain | Calculé | prime d'intérim |
  | HS | Heures supplémentaires | Gain | Calculé | heures supplémentaires |
  | ALF | Allocations familiales | Gain | Calculé | allocations familiales |
  | SCO | Prime de scolarité | Gain | Calculé | prime de scolarité |
  | LOG | Logement | Avantage légal | Barème par grade | — |
  | TRA | Transport | Avantage légal | Barème par grade | — |
  | ABS | Retenue pour absence | Retenue | Calculé | retenue pour absence |
  | CNSS | Cotisation CNSS | Retenue | Calculé | CNSS |
  | IPR | Impôt professionnel sur les rémunérations | Retenue | Calculé | IPR |
  | SYN | Cotisation syndicale | Retenue | Taux × base | salaire de base |
  | PRET | Remboursement de prêt | Retenue | Calculé | remboursement de prêt |
  | PRET-BQ | Retenue pour prêt bancaire | Retenue | Calculé | retenue pour prêt bancaire |
  | AVA | Avance sur salaire | Retenue | Montant saisi | — |
  | CNSS-P | CNSS, part patronale | Cotisation patronale | Taux × base | salaire de base |

  With their English labels and an order following the payslip model. The migration creates a
  missing code only and never changes an existing row.

### Pages and access

- **D10 — « Paie › Rubriques ».** The « Paie » menu entry opens the list of items open on a date:
  code, labels, nature, mode with its role or base, the taxable and contributable tags, the order;
  filtered by text and nature. Add, correct, replace at a date and close, with the generic edit
  dialog of the reference lists where it fits.
- **D11 — Who.** Rémunération and its chef edit (`paie.view/add/change_rubriquepaie`); every
  profile that opens Paie reads (the Direction RH); the others, the Administrateur système and the
  Auditeur included, get `403`. The audit log shows the changes to those who open Paie.

## Findings

- **The natures sort in payslip order, not alphabetically**: gains, deductions, statutory
  benefits, then employer contributions. The model's ordering ranks them; the frontend's list of
  natures follows the same order.
- **A role already held is reported under « Rôle »**, not at the top of the form: the database's
  exclusion constraint has no field of its own.
- **The reference lists' edition now serves another app.** `ModelPermission` reads the view's
  `MODULE` (Référentiels by default); the edit dialog learns a table's app for its permissions,
  its API path outside `/api/referentiels/`, and fields shown only for a mode. A hidden base or
  role is sent empty, so a row that changes mode does not keep it.
- **The first tab of « Paie »** is « Rubriques »; the scales of 6.2 will be the next tab.
- **The development database was behind** its migrations when the work started (day labourers,
  exit reasons); `migrate` brought it up to date before the new ones ran.
- **From the walkthrough**: the edit dialog's subtitle read « AVA — » (it looked for a `nom`); it
  now falls back on the `libelle`. The « Calcul » column shows the mode on one line and the role
  or base below it, so that it stays readable at laptop width.
- **A required base cannot be left empty when adding**: the dialog preselects « Salaire de base »
  once « Taux × base » is picked. The refusal of a missing base is met when correcting an item
  that had none, and shows under « Base ».
