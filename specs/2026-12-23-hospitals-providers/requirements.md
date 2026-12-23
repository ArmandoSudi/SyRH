# Hospitals and providers — requirements

Roadmap phase **7.1 Hospitals and providers**: the hospitals, pharmacies, laboratories and opticians the ARPTC works
with, each with its contact details and its agreements. First phase of Milestone 7 and first screen of the module Social.

Branch: `feature/hospitals-providers`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-07` (several hospitals and providers under agreement: « pharmacie, laboratoire,
  optique »). What comes next hangs on this list: a price list per hospital (`SOC-M-08`), a voucher that names its
  hospital (`SOC-M-02`), an invoice per hospital (`SOC-M-11`), the spending per hospital (`SOC-M-17`).
- **`Q13`**, partly answered: the hospitals send their invoices and price lists in Excel. How many providers there are,
  and which, is not known.
- **`missions.md`**: history is kept as dated records (principle 3); nothing is deleted (principle 8); care details are
  for Social and the Direction RH only (principle 9).
- **Already in place**: the profiles « Social » and « Chef de service — Social », and the permission `access_social`,
  held by them and the Direction RH. The « Social » menu opens a page that says the module is to come.

## Scope

### In scope **(asked)**

1. **« Social › Prestataires »**, the list of the providers: type, code, name, town, state of the agreement.
2. **A provider's card**: address, contact person, phone, email, and its agreements one after another: number, start,
   end.
3. **Adding and correcting** by Social and its chef; reading by the Direction RH.
4. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| The price list of a provider and its Excel import | Phase 7.2 |
| Vouchers, and the refusal of a provider without an agreement | Phase 7.3, which reads D8 |
| The provider's bank account and its payment | Phase 7.8 |
| The signed agreement, scanned; an alert before an agreement ends | Not chosen (**asked**) |
| The care each provider may give, discounts, terms of the agreement in SyRH | Not asked for |
| Importing the list from a file; exporting it | A few dozen rows typed by Social; exports are phase 9.2 |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-23. The others are working rules.

### The provider

- **D1 — One row per provider, `Prestataire` (asked)**: its type, a code, a name, an address, a town, a contact person,
  a phone, an email. The type, the code, the name and the town are required; the rest may be completed later.
- **D2 — Four types**: hôpital, pharmacie, laboratoire, optique. One type each: a hospital with its own pharmacy
  is a hospital. The types are in the code, because the later phases treat them differently.
- **D3 — The code is unique, for good**: saved in capitals, never given to another provider, whatever its state.
- **D4 — Two providers of one type and town never share a name**, ignoring capitals and extra spaces: the usual sign
  of a double entry. A chain with two branches in one town names them apart.
- **D5 — A provider is corrected in place**, its old values kept in the audit log. Its price lists, vouchers and
  invoices will all point to one row, so a change of name or address must not make a second provider. A voucher will
  keep the name it was printed with (7.3).
- **D6 — Same shape as the agents' contact details** for the phone and the email: the same rule and message, from one
  place in the code.

### The agreements

- **D7 — Dated records, `Convention` (asked)**: a number, a start, an end. The end is the last day covered, as on the
  signed paper and as for contracts; without an end, the agreement runs until one is entered. A renewal is a new
  agreement; the earlier one stays. The number is optional, as some agreements may have none.
- **D8 — Under agreement on a day**: an agreement of the provider covers that day. One function says so, for this screen
  and for the vouchers of 7.3.
- **D9 — Two agreements of one provider never overlap**, by a database constraint. When a renewal is entered while the
  agreement in force has no end, the message says to give it one first.
- **D10 — An agreement is corrected in place** for a typing error, or to end it early; it never moves to another
  provider. Neither a provider nor an agreement can be deleted. A provider entered by mistake has no agreement, so it
  can never receive a voucher.
- **D11 — The state is worked out, never stored**: « En vigueur », « À venir » (nothing today, one later),
  « Terminée » (the last one has ended), « Aucune ».

### Access and record

- **D12 — Social and its chef** add and correct; the **Direction RH** reads. Everyone else gets a 403, the
  Auditeur and the Administrateur système included, as they do not open Social.
- **D13 — No validation circuit**: this is reference data, as the banks. What is paid to a provider will be validated
  (7.8).
- **D14 — Audited under the module Social**, both tables: the Direction RH reads it in the audit log.

### API and screen

- **D15 — A new app, `apps/social`**, as `tech-stack.md` plans, under `/api/social/`: the providers with their
  agreements, creation and correction of each. No deletion. The list is not paginated and its number of queries does not
  grow with the providers.
- **D16 — « Social » opens on a page with tabs**, as « Paie »; « Prestataires » is the first and only one for now.
- **D17 — The list** filters by type, by state, and by text on the code, the name and the town; it opens on all the
  providers, sorted by name. The state shows a word, not only a colour.
- **D18 — The card opens in a panel** beside the list, with the agreements, newest first. On a phone it fills the
  screen.
- **D19 — A provider and its first agreement are typed in one form**, saved together or not at all. The agreement may
  be left out.

### Demo data and documentation

- **D20 — `create_demo_prestataires`**: about eight fictional providers, of the four types and the four states, one with
  a renewed agreement. Refused without `DEBUG`; run twice, it changes nothing the second time.
- **D21 — The user guide** gets a « Social » chapter with screenshots; the role matrix, `tech-stack.md` and the roadmap
  are updated.

## Open points

| Point | Assumption until answered |
| --- | --- |
| `Q13` — the list of the providers under agreement, with the type and the dates of each | Fictional providers in the demo; Social types the real ones |
| `Q13`, completed by this phase — do the agreements have a number and an end date, or renew by themselves? | Both are optional (D7) |

The merge waits for neither answer.

## Findings

- **F1 — Errors on both sides come back together**: the first version checked the agreement before the provider, so the
  form showed a wrong date, then, once corrected, a code already taken. Both now show at once (D19).
- **F2 — The code is also kept in capitals by the database**, or `hgk` and `HGK` could both exist after a write that
  skips the model (D3).
- **F3 — The filters work in the browser**, on the list already loaded: it is short and not paginated (D15, D17).
- **F4 — Rights without Django admin**: Social edits in SyRH's own screens, so its accounts get no « Statut équipe ».
  `READ_PERMISSIONS` of `roles.py`, which now also gives rights to write, is renamed `SCREEN_PERMISSIONS`.
- **F5 — The panel needs its width as a style**: a class is overridden by PrimeVue's own width, 300 px. The panel of the
  audit log has the same fault, older than this phase and left as it is.
- **F6 — An older audit test** compared an account's id with every entry of the module, a profile's included; the new
  rights made the two ids meet. It now looks at the accounts only.
