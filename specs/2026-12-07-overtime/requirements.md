# Overtime — requirements

Roadmap phase **5.6 Overtime**: hours worked beyond the normal day, entered with the responsable's
prior authorisation, classified by band and handed to Rémunération in the monthly statement
(`ADM-09`, `ADM-10`, `Q21`). Sixth phase of Milestone 5; it builds on the absences (5.2) and the
monthly statement (5.5).

Branch: `feature/overtime`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `ADM-09`: record overtime per agent and date, with the responsable's prior authorisation;
  - `ADM-10`: classify the hours by configured bands and rates: working day, night, weekly rest,
    public holiday;
  - `REM-23`: overtime rates are dated scales.
- **Open questions, table of operations**: entered by Administration du personnel with the prior
  authorisation, validated by the Chef de service; the Direction RH approves only beyond a monthly
  ceiling or the budget.
- **Open question Q21**, not answered: the ceiling. Working assumption: configurable, empty at first.
- **Open question Q11**: the rates are values to enter in SyRH, not to code.
- **Already in place**:
  - `validations.services.approbations`: hooks that send an operation to the Direction RH at
    submission, with the reason;
  - `ReleveAbsences` and `LigneReleve`: the monthly statement, its freeze and its corrections (5.5);
  - `JourFerie` and the dated general parameters;
  - the agent's documents and the pieces attached to an event.

## Scope

### In scope

1. The four bands, their dated rates, the night period and the monthly ceiling.
2. The overtime entry, its split by band and its validation.
3. The « Heures supplémentaires » page, with entry for several agents, and a card on the fiche.
4. Overtime in the monthly statement.

### Out of scope

| Item | Where it goes |
| --- | --- |
| Hourly rates and amounts | Milestone 6 (`REM-23`) |
| Cost of overtime per service, budget ceiling | Once pay gives amounts |
| Rate steps within a band (first hours of the week, then beyond) | Not planned; to confirm with the ARPTC |
| Each agent's working schedule | Not recorded; see « To confirm » |
| Requests before the work, inside SyRH | Not planned: the authorisation is a signed document |
| Overtime taken back as time off | Not planned |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-07.

### Bands and parameters

- **D1 — Four bands.** « Jour ouvrable », « Nuit », « Repos hebdomadaire » and « Jour férié ». The
  list is fixed; each hour belongs to one band only.
- **D2 — Which band applies.** Holiday first, then weekly rest, then night, then working day: night
  work on a Sunday is « Repos hebdomadaire ». The weekly rest is Sunday, as in the 26-day base
  (5.5 D3), so a Saturday is a working day.
- **D3 — Dated rates (asked).** A « Heures supplémentaires » tab in Référentiels holds a percentage
  per band, dated, one at a time (0 to 300). None is seeded; a band without a rate still collects
  its hours. This phase stores the rates; pay applies them.
- **D4 — The night period** is two general parameters, `nuit_debut` (19 h by default) and `nuit_fin`
  (5 h), whole hours.
- **D5 — The ceiling (asked)** is a general parameter, `plafond_heures_sup`, in hours per agent and
  calendar month (1 to 200), not seeded. No value open means no ceiling.

### The entry **(asked)**

- **D6 — Start and end.** One agent, a date, a start and an end time, and the work done. An end at
  or before the start is on the next day. SyRH splits the time between the bands, minute by minute,
  at midnight and at the edges of the night period. The split is computed, never stored on the
  entry.
- **D7 — Basic checks.** Times in steps of 15 minutes; at most 12 hours; not in the future (the end
  has passed); no overlap with another entry of the agent that is not rejected or cancelled.
- **D8 — In service.** The agent is under contract, not suspended and not gone on the day the work
  starts, and not absent that day. The other way round, an absence covering the first day of an
  overtime entry is refused until the entry is cancelled.
- **D9 — The authorisation.** Its date, the name of the person who authorised the work, and the
  signed document, all required to submit. Its date may not be after the day the work starts. The
  document has its own type, « Autorisation d'heures supplémentaires », seeded.
- **D10 — The circuit.** A new operation type « Heures supplémentaires », one operation per entry:
  draft, submitted, validated by the author's superior. A draft or rejected entry is corrected; a
  validated one is cancelled with a reason and entered again. Nothing is deleted.
- **D11 — Beyond the ceiling.** At submission, when the agent's hours of a calendar month, validated
  or awaiting validation, pass the ceiling open on that month's first day, the entry also needs the
  Direction RH, whatever the rule on « Circuits de validation », with the reason « Au-delà du
  plafond mensuel : N h sur P h. ». The decision is kept. Work over two months is checked against
  both.

### Screens

- **D12 — The page (asked).** « Heures supplémentaires » in the menu: every entry, newest first,
  filtered by month, service, agent and status, with the hours per band.
- **D13 — Several agents at once (asked).** « Ajouter des heures » takes one authorisation, one date
  and time, and several agents. The dialog shows the split before saving, and warns when an agent
  passes the ceiling. Each agent gets an entry, and a copy of the document in their file. All are
  saved and submitted together, or none, and each refused agent is named.
- **D14 — The fiche.** A card lists the agent's entries with the month's total. A draft or rejected
  entry is corrected there, a validated one cancelled.

### For pay **(asked)**

- **D15 — One monthly statement.** Overtime joins the statement of 5.5: a line per agent, month and
  band, in minutes, frozen at submission with the absences. Work that passes midnight on the last
  day of a month is split between the two months.
- **D16 — Corrections** work as for absences (5.5 D12): late or cancelled entries, and a holiday or
  night period changed afterwards, come as plus or minus time in the next statement, once only.
  Months validated before this phase held no overtime, so hours entered for them come as
  corrections.
- **D17 — Names.** The page becomes « Relevé pour la paie » and the operation « Relevé du mois ». The
  address, the permissions and the statements already validated do not change. Entries awaiting
  validation are listed with the pending absences.

### Access

- **D18.** Administration du personnel and its chef enter, correct and cancel. Whoever reads agent
  files reads the entries, as for absences; the document follows its type's confidentiality. The
  statement keeps its readers (5.5 D21) and shows neither the work done nor the document.

## To confirm with the ARPTC

- **The rates**, and whether the working-day rate rises after a number of hours in the week, as
  the labour code is understood to provide. Steps would be an addition to D1.
- **The night period**, 19 h to 5 h: the labour code text was not checked.
- **Saturday**: working day (D2) or weekly rest for agents who do not work on Saturdays.
- **Who is entitled**: whether directors and other cadres may be paid overtime. SyRH accepts every
  agent.
- **The ceiling** (`Q21`), per agent, and whether one per service is needed.
- **The normal working day**: without it, SyRH cannot refuse hours inside normal working time.

## Findings

- **The authorisation is a direct link on the entry (D9)**, not a piece of the event framework: one
  document often covers several days. The same file sent again for an agent is not stored twice;
  the document already in their file is used.
- **The screens leave no draft (D10).** The page and the fiche save and submit together. Drafts
  remain possible in the model; what is corrected on the fiche is in practice a rejected entry.
- **Submitting again checks again.** A rejected absence or overtime entry is checked against what
  was entered meanwhile, so the two cannot end up on the same day (D8).
- **The month filter (D12)** reads the day the work starts. The statement splits the last night of
  a month between the two (D15).
- **Hours before the first statement never reach pay.** Corrections cover the months already
  validated (5.5 D12); overtime entered for a month before the first statement stays on the fiche
  only, as absences do. The first statement must be chosen early enough.
- **Closing the night period without a successor** stops overtime entry with a message naming the
  missing parameter.
- **A refusal shows at the top of the dialog**, scrolled into sight: at the bottom it was hidden on
  a phone.
