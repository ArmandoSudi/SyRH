# Seniority — requirements

Roadmap phase **3.5 Seniority**: an agent's seniority is computed from the hiring date and stops
while a suspension of a type that does not count is in progress, the mise en disponibilité today
(`SOC-07`, `CAR-10`, `Q3`). Fifth phase of Milestone 3 (Gestion de carrière), building on
[3.4 Suspensions](../2026-12-01-suspensions/requirements.md).

Branch: `feature/seniority`. Plan: [`plan.md`](plan.md). Merge criteria:
[`validation.md`](validation.md).

## Context

- **Cahier des charges**:
  - `SOC-07`: compute age and seniority from the birth and hiring dates; seniority is suspended
    during a mise en disponibilité.
  - `CAR-10`: compute seniority and trigger the annual bonus (prime d'annuité, the same as the
    payslip's seniority bonus) on each anniversary, by the scale per grade. The bonus is
    Milestone 6 (`REM-26`).
  - `CAR-14`: flag the agents reaching 30 years of career (phase 3.7, alerts 4.2).
- **`docs/questions-ouvertes.md`**:
  - `Q3` (answered 2026-11-26): during a mise en disponibilité seniority is suspended; that period
    does not count toward the 30 years.
  - `Q6` (answered): the seniority bonus is the annual bonus, with a scale by grade.
- **`missions.md`**: principles 1 (the database is the product: computed, never stored), 3 (history
  never overwritten), 6 (rules are parameters); the fixed rules on détachement (counts toward the
  30 years) and mise en disponibilité (does not).
- **Already in place**:
  - `apps/agents/durees.py` (2.10): `anciennete_au(agent, jour)` from the first validated
    contract, running while under contract or before a later one (gaps between contracts count),
    stopping after the last contract ends; years, months and days; never stored;
  - `referentiels.TypeSuspension.compte_anciennete` (1.6): DISPO off, DETA on;
  - `agents.Suspension` and `agents.Reprise` (3.4): chains of validated periods, ended by a
    validated reprise, past the planned end included;
  - the summary header shows « Ancienneté ».
- **Next phases**: 3.7 retirement forecast (30 years of career) and 4.2 alerts read the same
  computation; Milestone 6 applies the annual bonus.

## Scope

### In scope

1. **Seniority net of the suspensions that do not count**, by the type's flag.
2. **The annuité**: completed years, the reference date they run from, the next anniversary.
3. **One measure for the 30-year career** (3.7 reads it).
4. **Display** on the summary: seniority, the time not counted, the next annuité.
5. **User guide, roadmap, tech stack and changelog.**

### Out of scope

| Item | Where it goes |
| --- | --- |
| The annual bonus amount, by grade | Milestone 6 (6.5) |
| Retirement forecast at 30 years or 65 | Phase 3.7 |
| Alerts before an anniversary or the 30 years | Phase 4.2 |
| A seniority column in the agent list | Not built **(asked)** |
| Excluding the gaps between contracts | Not built: gaps keep counting **(asked)**, open point |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-02.

### The computation

- **D1 — Still computed, never stored.** Seniority stays in `durees.py`, read when needed, from
  the validated contracts and the validated suspensions and reprises.
- **D2 — The type's flag decides.** **(asked)** A validated suspension stops seniority when its
  type does not count (`compte_anciennete` off). Each period reads its own type's flag. Today a
  mise en disponibilité stops it and a détachement does not; HR changes the rule in Référentiels.
- **D3 — Until the reprise.** **(asked)** A period stops seniority from its first day; the chain's
  last period stops it until the day before its validated reprise, past the planned end included,
  as for the status (3.4 D8, D9). Pending or rejected suspensions and reprises change nothing.
- **D4 — Gaps keep counting.** **(asked)** Seniority runs from the hiring date, as in 2.10; after
  the last contract ends it stops after its last day. Only the suspensions of D2 are taken out.
- **D5 — The days not counted.** The days of D2 and D3 that fall between the hiring date and the
  day are summed; seniority is the duration from the **reference date**, the hiring date moved
  forward by those days, to the day (or to the end of D4). Years, months and days as today.
- **D6 — A flag corrected in place applies to every suspension of that type**, past ones too: a
  correction says the rule was always so. A real change of rule is a type replaced at a date
  (1.6 D8): suspensions keep the type they were recorded with.

### The annuité

- **D7 — Anniversaries.** **(asked)** The completed years are the annuités reached; the next
  annuité is the next anniversary of the reference date after the day. While seniority is stopped
  (a suspension that does not count in progress), there is no next date: it is « suspendue ».
  Milestone 6 reads the completed years on the first day of each pay period.

### One measure

- **D8 — The 30-year career is the same measure.** **(asked)** `Q3` makes the mise en
  disponibilité count neither for seniority nor for the 30 years, and the détachement count for
  both: 3.7 reads the same computation (`carriere_au` is `anciennete_au`).

### Display

- **D9 — On the summary.** **(asked)** The header keeps « Ancienneté », now net of the
  suspensions that do not count; underneath, when any day is taken out, « dont N non comptés
  (mise en disponibilité) », and the next annuité date or « Annuité suspendue ». The API returns
  them with the seniority (`jours_non_comptes`, `date_reference`, `prochaine_annuite`,
  `suspendue`).

## Findings

- **Moving the reference date by days, not by calendar time.** Taking out 1827 days that include
  two leap days moves the reference date to 2 January, so five calendar years of work before the
  suspension show as 4 years 11 months 30 days. This is the usual way of shifting a seniority date;
  a test records it. If HR expects whole calendar periods taken out instead, D5 changes.
- **One fixed query more on the agent detail.** The suspensions are prefetched with their type and
  reprise for the seniority (9 queries, still fixed); the older tests comparing the whole result or
  the detail's seniority keys were updated to the new fields.
- **Walkthrough on the scratch servers (2026-12-02).** Every step passed: Ngalula « 4 ans 1 mois »,
  « dont 792 jours non comptés », « Annuité suspendue »; Kahindo (détachée) running, next annuité
  01/02/2027; Mukendi's next annuité 01/01/2027; with DETA corrected to « ne compte pas » in
  Référentiels, Kahindo showed 427 days not counted and « Annuité suspendue », and back once
  restored (restored through the same endpoint the form uses); dark theme at phone width without
  horizontal scroll.

## Open points

- **Gaps between contracts (D4).** They count today; the stakeholders may want them excluded.
- **Seniority of the détachement for the annual bonus.** The détachement counts toward seniority,
  but the agent receives no pay while détaché (`Q4`); the bonus resumes on return with the years
  counted. To confirm with Rémunération in Milestone 6.
