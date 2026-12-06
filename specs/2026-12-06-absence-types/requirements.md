# Absence types — requirements

Roadmap phase **5.1 Absence types**: the reference table of the kinds of absence and leave, with
their effect on pay and the rules their entries will follow. First phase of Milestone 5
(Administration du personnel); absences themselves are entered from phase 5.2.

Branch: `feature/absence-types`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - « Types d'absence et de congé, avec leur effet sur la paie » (reference data, section 5);
  - `ADM-02`: absences by type: congé annuel, congé de circonstance, maladie, maternité,
    mission, absence autorisée, absence injustifiée;
  - `ADM-03`: the supporting document each type requires (certificat médical, ordre de
    mission);
  - `ADM-04`: annual leave entitlement and balance (phase 5.3);
  - `ADM-05`, `ADM-06`, `REM-27`: maternity (3 months, transport not paid) and sick leave (1 day
    to 6 months, a deduction);
  - `ADM-07`: unpaid absences go to pay after validation.
- **Open question Q8** (`docs/questions-ouvertes.md`): during sick leave, does the deduction
  cover transport only or the whole salary, pro rata of the days? MVP hypothesis: transport pro
  rata, the rest kept.
- **Proposed circuits** (`questions-ouvertes.md`): annual and sick leave are entered by
  Administration du personnel and validated by the chef de service, without the Direction RH.
- **`missions.md`**: no time-clock interface: Administration du personnel enters the days of
  absence; principle 9 (least privilege); every change audited.
- **Already in place**:
  - dated reference tables (`date_ouverture`, `date_fermeture`, never deleted, codes unique per
    period), edited on the Référentiels screen by the reference editors and audited;
  - document types (`referentiels.TypeDocument`); the demo list already has `CMD` « Certificat
    médical », added for this phase;
  - the pattern of a type whose rules are fixed once records use it (`RegleFixeMixin`,
    suspensions and sanctions);
  - the validation workflow (phase 1.13), which 5.2 will use for absences.

## Scope

### In scope

1. **`referentiels.TypeAbsence`**: code, name, pay effect, required document, maximum
   duration, counts against annual leave, needs validation; dated, never deleted.
2. **The seven types of `ADM-02`**, loaded by a data migration.
3. **API** `/api/referentiels/types-absence/`, read by every Référentiels reader, written by the
   reference editors.
4. **A Référentiels tab « Absences »**: list, add, edit, close.
5. **User guide, roadmap, tech stack, changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| Entering absences, the document, validation | Phase 5.2 |
| Annual leave entitlement, balance, carry-over | Phase 5.3 |
| Maternity and sick leave periods, the sick leave cumul | Phase 5.4 |
| Days of absence for pay | Phase 5.5 |
| Computing the deduction | Milestone 6 (pay), reading the type's effect |
| Per-component pay rules | Not done: one effect per type **(asked)** |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-06.

### The table

- **D1 — A dated reference table.** **(asked)** `referentiels.TypeAbsence(code, nom, effet_paie,
  type_document, duree_max, unite_duree, compte_conge, avec_validation, date_ouverture,
  date_fermeture)`, like the other flat reference lists: opening date, optional closing date
  (the first day it no longer exists), code unique among the types open on any common day, never
  deleted. A closed type is no longer offered for new entries; past entries keep it.
- **D2 — One pay effect per type.** **(asked)** `effet_paie`, one of:
  - `remuneree` — « Rémunérée »: no effect on pay;
  - `transport_retenu` — « Transport non versé »: the transport component is not paid for the
    days of absence;
  - `retenue_salaire` — « Retenue sur salaire »: the whole salary is withheld pro rata of the
    days (available for when Q8 is answered);
  - `non_remuneree` — « Non rémunérée »: the days are unpaid (`ADM-07`).
  Milestone 6 reads it; 5.1 only stores it.
- **D3 — Sick leave follows the Q8 hypothesis.** **(asked)** Maladie is seeded « Transport non
  versé » (pro rata of the days, the rest kept). When ARPTC answers Q8, the reference editors
  change the type (or close it and open a successor if absences already use it, D7).
- **D4 — Required document.** **(asked)** `type_document`, optional: the piece an entry of this
  type must carry in 5.2 (`ADM-03`). When set, the type stays within its document type's period,
  as exit reasons do.
- **D5 — Maximum duration.** **(asked)** `duree_max` (positive integer, optional) with
  `unite_duree` (`jours` or `mois`): an entry longer than this is refused in 5.2. Months because
  the cahier des charges says « trois mois » and « six mois », counted with the existing
  `ajoute_mois`. Both set or both empty.
- **D6 — Counts against leave; needs validation.** **(asked)** `compte_conge`: the days come off
  the annual leave balance (read by 5.3); such a type must be « Rémunérée ». `avec_validation`:
  entries go through the validation circuit (5.2); on by default.
- **D7 — Rules fixed once used.** Once absences use a type (from 5.2), its pay effect, maximum
  duration, leave and validation flags no longer change: close it and open a successor
  (`RegleFixeMixin`, as for suspensions and sanctions). In 5.1 nothing uses a type yet; the rule
  is wired and tested with 5.2.

### The seed

- **D8 — The seven types of `ADM-02`.** **(asked)** Loaded by a data migration, open from the
  day of the migration, editable afterwards (an editor corrects the opening date when imported
  history needs an earlier one; see the findings):

  | Code | Nom | Effet sur la paie | Pièce exigée | Durée max | Compte sur le congé | Validation |
  | --- | --- | --- | --- | --- | --- | --- |
  | `CA` | Congé annuel | Rémunérée | — | — | Oui | Oui |
  | `CC` | Congé de circonstance | Rémunérée | — | — | Non | Oui |
  | `MAL` | Maladie | Transport non versé | Certificat médical | 6 mois | Non | Oui |
  | `MAT` | Maternité | Transport non versé | Certificat médical | 3 mois | Non | Oui |
  | `MIS` | Mission | Rémunérée | Ordre de mission | — | Non | Oui |
  | `AUT` | Absence autorisée | Rémunérée | — | — | Non | Oui |
  | `INJ` | Absence injustifiée | Non rémunérée | — | — | Non | Oui |

- **D9 — Document types for the seed.** The migration links `CMD` « Certificat médical » and
  `ODM` « Ordre de mission » when document types with those codes are open that day, and creates
  none; otherwise the reference editors set the piece on the « Absences » tab.
  `create_demo_pieces` adds `ODM` and links both to the seeded types left without a piece.
  « Absence autorisée » is assumed paid, to be confirmed with ARPTC.

### Access and screen

- **D10 — Who reads and edits.** **(asked)** Every profile that opens Référentiels reads the
  types; the reference editors add, change and close them, as for the other reference tables.
  Every change is audited; nothing is deleted.
- **D11 — A Référentiels tab « Absences ».** **(asked)** A list (code, name, pay effect, piece,
  maximum duration, leave, validation, period) at a chosen date, so an earlier date shows the
  types closed since; a dialog to add, correct, replace at a date or close, like the other
  reference tabs. French labels and messages.

## Findings

- **The seed opens on the migration day and creates no document type (D8, D9 changed).** The
  first design created `CMD`/`ODM` open from 01/01/2000. Tests and the demo create `CMD` from
  2015 with their own rows, and a second `CMD` from 2000 would have collided with the
  one-per-period rule. Opening the types on the migration day keeps them inside any document
  type's period. Imported absences from before the go-live need an earlier opening, which the
  reference editors can correct before the import (phase 5.2 or the data import).
- **A date picker, not « Voir les types fermés » (D11 changed).** The tab follows the other flat
  reference tabs (Fonctions, Banques, Sanctions et distinctions): a « Types d'absence au » date.
  A closed type shows at an earlier date. The walkthrough's step 4 was checked this way.
- **New types start paid and validated in the dialog.** The add dialog opens with
  « Rémunérée » and « Avec validation » set, as the database defaults are (D2, D6). Before the
  fix found in the walkthrough, the switch started off.
- **`unite_duree` may come as null.** The dialog sends `null` for an empty choice; the
  serializer stores it as "" (no unit), as the model expects.
- **`filterByCodeAndName` now accepts a null piece label.** A type without a piece has
  `type_document_libelle: null`.
- **The certificat médical is confidential in the demo.** Only Social, its Chef de service and
  the Direction RH read `CMD` pieces (`create_demo_pieces`). Phase 5.2 must decide who reads the
  certificat attached to a maladie or maternité absence, for instance the validator.
- **« Absence autorisée » is assumed paid** (D9), to confirm with ARPTC alongside Q8.
- **Two admin tests found an audit entry by id alone.** Run on their own, they could meet a
  `typealerte` entry with the same id. They now filter on the table too.
