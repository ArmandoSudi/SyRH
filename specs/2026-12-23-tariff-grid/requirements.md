# Tariff grid — requirements

Roadmap phase **7.2 Tariff grid**: the prices each provider has agreed with the ARPTC, act by act, in dated versions,
typed in SyRH or imported from Excel.

Branch: `feature/tariff-grid`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-08` (each hospital's grid: act code, label, category, unit price, currency),
  `SOC-M-09` (typed, or imported from the hospital's Excel file, « format à définir par l'ARPTC »), `SOC-M-10` (each
  version is dated; an invoice is checked against the grid in force on the day of the care).
- **What comes next**: the invoice control (7.7) reports an act that is not in the grid and a price above the grid's.
- **`Q13`**, partly answered: the hospitals send their grids in Excel; the ARPTC wants to type the prices in SyRH. The
  columns of the hospitals' files are not known.
- **Already in place**: the providers, with their rights (7.1); dated versions, for the pay scales (6.2); an Excel
  template read whole or refused with all its errors, for the parallel run (6.18).

## Scope

### In scope **(asked)**

1. **Dated versions** of each provider's whole grid.
2. **The Excel template of SyRH**, empty or filled with a version, and its import, after showing what changes.
3. **Entry by hand**: a version started from a copy of the one before, or empty; acts added, corrected, withdrawn.
4. **« Social › Tarifs »**: the versions of a provider, their acts, the comparison of a version with the one before.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Reading a hospital's own file, with its own columns | Once `Q13` is answered; until then it is copied into the template |
| An approval of the versions | Not chosen (**asked**) |
| The check of invoices; the freeze of a grid used by a settled invoice | Phase 7.7 |
| Exchange rates between USD and CDF | Phases 7.7 and 7.8, if the ARPTC needs them |
| One list of acts common to all the providers | Not asked for: each provider has its own codes |
| Discounts, packages, prices by category of agent | Not asked for |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-23. The others are working rules.

### The versions

- **D1 — A version holds the whole grid of a provider from a date (asked)**: `GrilleTarifaire`, with a provider and a
  start date. It applies until the day before the provider's next version. An act missing from it has no price.
- **D2 — One version in use per provider and date.** Importing again at the same date replaces it, after a
  confirmation. The replaced version stays readable, marked « Remplacée », and no longer counts.
- **D3 — A version entered by mistake is cancelled**, never deleted: marked « Annulée », it no longer counts, and the
  one before goes on. Its start date can be corrected.
- **D4 — No approval (asked)**: a version counts as soon as it is saved, from its date. Every change is audited. Phase
  7.7 will freeze what a settled invoice has used.
- **D5 — A grid does not depend on the agreement**: a version may start before or after one. Whether the provider may
  receive a voucher stays the agreement's business (7.1, D8).

### The acts

- **D6 — An act, `Tarif`**: a code, a label, a category, a unit price and a currency. The category may be left out;
  the rest is required.
- **D7 — The code is the provider's own**, saved in capitals, once per version. It is how an act is followed from one
  version to the next, and how an invoice line will be matched.
- **D8 — The currency is USD or CDF, on each act**, never guessed: an act without one is refused. SyRH converts nothing.
- **D9 — The price is above zero, to the cent.** An empty, zero, negative or unreadable price is refused. So is a price
  with more than two decimals, except the dust a formula leaves (under 0.0001), which is rounded.
- **D10 — The category is free text**; one written with other capitals, accents or spaces takes the spelling already
  used in the version, so that the filter shows it once.
- **D11 — An act withdrawn by hand** leaves the grid but not the database.

### The Excel file

- **D12 — One template, SyRH's (asked)**: a sheet named after the provider, the columns Code, Libellé, Catégorie, Prix
  unitaire and Devise, and a sheet of instructions. It is downloaded empty, or filled with a version, which gives the
  export and a quick way to prepare the next version. The codes are cells of text, so that `0012` stays `0012`.
- **D13 — All or nothing (asked)**: a file with errors saves nothing and lists them all, by row and column. Another
  provider's file, a missing or unknown column, or something other than an `.xlsx` is refused at once. At most 5 MB and
  10,000 acts.
- **D14 — The changes are shown before saving (asked)**: acts added, withdrawn, with another price or currency, with
  another label or category, and unchanged. Nothing is saved until « Enregistrer la version »; the same file is then
  sent again and read again, so nothing waits on the server.
- **D15 — The reading shares its code with the parallel run's**: opening the workbook, the limits, the errors by cell,
  the amounts. One place in the code.

### The comparison

- **D16 — Any version is compared with the one before it**, by code. A price change shows both prices, the difference
  and its percentage, the largest first; a change of currency shows both prices and no percentage.

### What the later phases read

- **D17 — Two functions, and nothing else, give a price**: the grid in force for a provider on a day, and the price of
  an act on a day, or none.

### Access, record and speed

- **D18 — Same rights as the providers (7.1)**: Social and its chef write, the Direction RH reads and downloads,
  everyone else gets a 403.
- **D19 — The audit log**, module Social: one entry for a version, with its origin (import with the file's name, copy or
  by hand) and its number of acts; one entry for each act then added, corrected or withdrawn by hand. An import does
  not write one entry per act: the version itself keeps them.
- **D20 — The acts are read by page**, with the filters applied by the server; the number of queries does not grow with
  the acts. A grid of 3,000 acts is imported in under 10 seconds.

### Screens

- **D21 — « Social › Tarifs »**: choose a provider, then a version, the one in force today by default. The acts filter by
  category and by text on the code and the label. The provider's card (7.1) leads there.
- **D22 — « Nouvelle version »** asks for a date and a start: an Excel file, a copy of the version in use before that
  date, or an empty grid.

### Demo data and documentation

- **D23 — `create_demo_tarifs`**, on the demo providers: two versions for one hospital, with acts added, withdrawn and
  repriced; one version for a pharmacy, in CDF. A command writes a filled template, with or without errors, to try the
  import. Refused without `DEBUG`; run twice, they change nothing the second time.
- **D24 — The user guide** is extended with screenshots; `Q13`, the role matrix, `tech-stack.md` and the roadmap are
  updated.

## Open points

| Point | Assumption until answered |
| --- | --- |
| `Q13` — the columns of the hospitals' files | Copied into the template of D12 |
| `Q13`, completed by this phase — does every hospital give each act a code? | Yes; otherwise Social makes one up, and the invoices must carry it |
| `Q13`, completed by this phase — are the prices in USD, in CDF, or both? | Both are possible, act by act (D8) |

The merge waits for none of these answers.

## Findings

- **F1 — « 15.000 » typed as text is refused**: it may mean fifteen thousand, and would have been read as fifteen. A
  price written as text has two decimals at most; the message says to leave out the thousands separator (D9).
- **F2 — A save is tied to its preview**: the preview gives a fingerprint of the file and of the versions it was compared
  with. If either has changed since, the save is refused and the changes must be read again (D14).
- **F3 — The last version stayed open after an import** when « Changements » was displayed: two readings crossed. The new
  version now opens, and a test covers it (D21).
- **F4 — The current version needs no freeze yet**: an act can be corrected in a version in force, or in a past one.
  Phase 7.7 must refuse it once a settled invoice has used the version (D4).
- **F5 — Volume**: with 3,000 acts, a preview takes 0.3 s, an import 0.7 s, a comparison under 0.1 s.
